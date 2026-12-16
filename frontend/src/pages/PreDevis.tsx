import { Fragment, useEffect, useMemo, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Check,
  ClipboardList,
  FileDown,
  NotebookPen,
  Pencil,
  Plus,
  RefreshCw,
  ScanSearch,
  ScrollText,
  ShieldCheck,
  Trash2,
  Upload,
  Wrench,
} from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, Origine, PageHeader, Source, Tva } from '../components/ui'
import {
  api,
  type DevisEnregistre,
  type LigneDemande,
  type NoteChantierApi,
  type PreDevisChiffre,
  type PreDevisDemande,
} from '../api/client'
import { useApi } from '../api/useApi'
import { formatEur, formatNombre } from '../lib/format'
import { statutNote } from '../lib/labels'

const NOTE_GAUDIN_TEXTE = `visite Gaudin 14/10
salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok
cuisine fenetre 2v pvc blanc 115x125 env.
maison 1978 -> tva réduite normalement
3 VR élec, motorisation somfy demandée
attention accès jardin étroit, prévoir 2 pers`

const EXTRAIT_GAUDIN: Record<string, string> = {
  'KL-BAIE-ALU-02': 'baie 240 alu RAL 7016',
  'PVC-FEN-CONF-04': 'fenetre 2v pvc blanc 115x125',
  'VR-ELEC-SOMFY-09': '3 VR élec, motorisation somfy',
}

const MAJ_DEPOSE = 'MAJ-CHNT-DEPOSE-07'
const MAJ_ACCES = 'MAJ-CHNT-ACCES-08'
const MAJ_CENTRE = 'MAJ-CHNT-CENTRE-09'

const ETAPES = ['Note chargée', 'Extraction', 'Chiffrage', 'Validation Bruno']

const controles = [
  { id: 'prix', label: 'Prix et quantités vérifiés' },
  { id: 'tva', label: 'Taux de TVA et règles RGE vérifiés' },
  { id: 'attest', label: 'Attestation TVA réduite à demander au client' },
]

interface LigneEditable {
  id: string
  ref_produit: string
  quantite: number
  logement_plus_2ans: boolean | null
  local_pro: boolean | null
  coef_marge_manuel: string
  extrait?: string
}

const FALLBACK_NOTE: NoteChantierApi = {
  id: 0,
  chantier_id: null,
  fichier: 'note_01.txt',
  client_nom: 'M. et Mme Gaudin',
  source_type: 'texte',
  contenu_brut: NOTE_GAUDIN_TEXTE,
  entites_extraites: {
    client: 'M. et Mme Gaudin',
    ville: '',
    type_bien: 'maison',
    annee_construction: 1978,
    logement_plus_2ans: true,
    local_pro: false,
    contraintes: ['depose_totale', 'etage_sans_ascenseur'],
    ouvrages: [
      { ref_produit: 'KL-BAIE-ALU-02', quantite: 1, extrait: EXTRAIT_GAUDIN['KL-BAIE-ALU-02'] },
      { ref_produit: 'PVC-FEN-CONF-04', quantite: 1, extrait: EXTRAIT_GAUDIN['PVC-FEN-CONF-04'] },
      { ref_produit: 'VR-ELEC-SOMFY-09', quantite: 3, extrait: EXTRAIT_GAUDIN['VR-ELEC-SOMFY-09'] },
    ],
    hors_catalogue: [],
    zones_ombre: ['Dimensions de la baie à confirmer : note « 240 » vs catalogue KL-BAIE-ALU-02 (215 × 210 cm)'],
    budget_cible_ttc: null,
    facturation_echelonnee: false,
    statut_suggere: 'pre_devis',
  },
  pre_devis_propose: {
    lignes: [
      { ref_produit: 'KL-BAIE-ALU-02', quantite: 1, majorations: [MAJ_DEPOSE] },
      { ref_produit: 'PVC-FEN-CONF-04', quantite: 1 },
      { ref_produit: 'VR-ELEC-SOMFY-09', quantite: 3 },
    ],
    majorations_chantier: [],
    logement_plus_2ans: true,
    local_pro: false,
    hors_catalogue: [],
  },
  statut_note: 'pre_devis',
  created_at: null,
}

function nettoyerContenuNote(brut: string): string {
  return brut
    .split('\n')
    .filter((l) => !l.trim().startsWith('[DONNÉES FICTIVES'))
    .join('\n')
    .trim()
}

function nomClientAffiche(note: NoteChantierApi): string {
  const brut = (note.client_nom || note.entites_extraites?.client || 'Client à identifier').trim()
  if (note.fichier === 'note_01.txt' && brut.toLowerCase() === 'gaudin') {
    return 'M. et Mme Gaudin'
  }
  return brut
}

function construireLignesInitiales(note: NoteChantierApi): LigneEditable[] {
  const ouvrages = note.entites_extraites?.ouvrages ?? []
  const proposees = note.pre_devis_propose?.lignes ?? []
  if (proposees.length > 0) {
    return proposees.map((l, idx) => ({
      id: `${note.id}-${l.ref_produit}-${idx}`,
      ref_produit: l.ref_produit,
      quantite: l.quantite,
      logement_plus_2ans: l.logement_plus_2ans ?? null,
      local_pro: l.local_pro ?? null,
      coef_marge_manuel: l.coef_marge_manuel ? String(l.coef_marge_manuel) : '',
      extrait: ouvrages[idx]?.extrait ?? EXTRAIT_GAUDIN[l.ref_produit],
    }))
  }
  return ouvrages.map((o, idx) => ({
    id: `${note.id}-${o.ref_produit}-${idx}`,
    ref_produit: o.ref_produit,
    quantite: Math.max(1, o.quantite || 1),
    logement_plus_2ans: null,
    local_pro: o.local_pro ?? null,
    coef_marge_manuel: '',
    extrait: o.extrait,
  }))
}

function objetDepuisNote(note: NoteChantierApi): string {
  const ouvrages = note.entites_extraites?.ouvrages ?? []
  if (note.fichier === 'note_01.txt') {
    return 'Baie coulissante alu, fenêtre PVC 2 vantaux, 3 volets roulants motorisés'
  }
  if (ouvrages.length > 0) {
    return ouvrages.map((o) => `${o.quantite} × ${o.extrait || o.ref_produit}`).join(', ')
  }
  return `Travaux de menuiserie — ${nomClientAffiche(note)}`
}

export function PreDevis() {
  const [searchParams, setSearchParams] = useSearchParams()
  const noteParam = searchParams.get('note')

  const notesReq = useApi(api.notesChantier)
  const produitsReq = useApi(api.produits)

  const notesDepuisApi = (notesReq.data?.notes.length ?? 0) > 0
  const listeNotes = useMemo(() => {
    if (!notesDepuisApi || !notesReq.data) return [FALLBACK_NOTE]
    return [...notesReq.data.notes].sort((a, b) => a.id - b.id)
  }, [notesDepuisApi, notesReq.data])

  const [noteSelectionneeId, setNoteSelectionneeId] = useState<number>(0)
  const noteActive = useMemo(() => {
    const trouvee = listeNotes.find((n) => n.id === noteSelectionneeId)
    if (trouvee) return trouvee
    return listeNotes.find((n) => n.fichier === 'note_01.txt') ?? listeNotes[0]
  }, [listeNotes, noteSelectionneeId])

  // État éditable du pré-devis courant
  const [clientNom, setClientNom] = useState<string>(FALLBACK_NOTE.client_nom)
  const [ville, setVille] = useState<string>('')
  const [objet, setObjet] = useState<string>(objetDepuisNote(FALLBACK_NOTE))
  const [lignes, setLignes] = useState<LigneEditable[]>(() => construireLignesInitiales(FALLBACK_NOTE))
  const [depose, setDepose] = useState<boolean>(true)
  const [acces, setAcces] = useState<boolean>(false)
  const [centre, setCentre] = useState<boolean>(false)
  const [logementPlus2Ans, setLogementPlus2Ans] = useState<boolean>(true)
  const [localPro, setLocalPro] = useState<boolean>(false)
  const [budgetCible, setBudgetCible] = useState<string>('')
  const [horsCatalogue, setHorsCatalogue] = useState<string[]>([])

  // Modes & actions UI
  const [edition, setEdition] = useState<boolean>(false)
  const [ajoutNoteOuvert, setAjoutNoteOuvert] = useState<boolean>(false)
  const [nouveauClient, setNouveauClient] = useState<string>('')
  const [nouveauTexte, setNouveauTexte] = useState<string>('')
  const [actionNoteEnCours, setActionNoteEnCours] = useState<boolean>(false)
  const [messageNote, setMessageNote] = useState<{ tone: 'success' | 'danger' | 'info'; texte: string } | null>(null)
  const uploadNoteRef = useRef<HTMLInputElement>(null)
  const hydrateNoteCleRef = useRef<string>('init-0')

  // Validation humaine Bruno
  const [coches, setCoches] = useState<Record<string, boolean>>({})
  const [devis, setDevis] = useState<DevisEnregistre | null>(null)
  const [envoi, setEnvoi] = useState<boolean>(false)
  const [erreurEnvoi, setErreurEnvoi] = useState<string | null>(null)

  function hydraterDepuisNote(note: NoteChantierApi, conserverCoches = false) {
    const entites = note.entites_extraites ?? {}
    const propose = note.pre_devis_propose
    const majChantier = propose?.majorations_chantier ?? []
    const majLignes = (propose?.lignes ?? []).flatMap((l) => l.majorations ?? [])
    const toutesMaj = new Set([...majChantier, ...majLignes])

    setClientNom(nomClientAffiche(note))
    setVille(entites.ville ?? '')
    setObjet(objetDepuisNote(note))
    setLignes(construireLignesInitiales(note))
    setDepose(toutesMaj.has(MAJ_DEPOSE) || (entites.contraintes ?? []).includes('depose_totale'))
    // Pour note_01.txt, on garde l'accès étroit en suggestion décochée au départ comme la maquette Bruno
    const accesParDefaut =
      note.fichier === 'note_01.txt'
        ? false
        : toutesMaj.has(MAJ_ACCES) || (entites.contraintes ?? []).includes('etage_sans_ascenseur')
    setAcces(accesParDefaut)
    setCentre(toutesMaj.has(MAJ_CENTRE) || (entites.contraintes ?? []).includes('hyper_centre_abf'))
    setLogementPlus2Ans(propose?.logement_plus_2ans ?? entites.logement_plus_2ans ?? true)
    setLocalPro(propose?.local_pro ?? entites.local_pro ?? false)
    const budgetVal = propose?.budget_cible_ttc ?? entites.budget_cible_ttc ?? null
    setBudgetCible(budgetVal ? String(budgetVal) : '')
    setHorsCatalogue([...(propose?.hors_catalogue ?? entites.hors_catalogue ?? [])])
    setDevis(null)
    if (!conserverCoches) setCoches({})
    setErreurEnvoi(null)
    setEdition(false)
  }

  // Synchronise la sélection initiale lorsque la liste des notes API arrive ou si ?note= change
  useEffect(() => {
    if (!notesDepuisApi) return
    const cibleParam = noteParam ? Number(noteParam) : null
    const noteCible =
      (cibleParam ? listeNotes.find((n) => n.id === cibleParam) : null) ??
      listeNotes.find((n) => n.fichier === 'note_01.txt') ??
      listeNotes[0]
    if (!noteCible) return

    const cle = `${noteCible.id}-${noteCible.statut_note}-${JSON.stringify(noteCible.pre_devis_propose ?? null)}`
    if (hydrateNoteCleRef.current !== cle) {
      const premiereSynchroMemeNote =
        hydrateNoteCleRef.current === 'init-0' && noteCible.fichier === 'note_01.txt' && !noteParam
      hydrateNoteCleRef.current = cle
      setNoteSelectionneeId(noteCible.id)
      hydraterDepuisNote(noteCible, premiereSynchroMemeNote)
    }
  }, [notesDepuisApi, listeNotes, noteParam])

  function selectionnerNote(note: NoteChantierApi) {
    setMessageNote(null)
    setNoteSelectionneeId(note.id)
    const cle = `${note.id}-${note.statut_note}-${JSON.stringify(note.pre_devis_propose ?? null)}`
    hydrateNoteCleRef.current = cle
    hydraterDepuisNote(note)
    if (note.id > 0) {
      setSearchParams({ note: String(note.id) }, { replace: true })
    }
  }

  async function gererUploadNote(e: ChangeEvent<HTMLInputElement>) {
    const fichier = e.target.files?.[0]
    e.target.value = ''
    if (!fichier) return
    setActionNoteEnCours(true)
    setMessageNote(null)
    try {
      const res = await api.uploadNoteChantier(fichier)
      setMessageNote({ tone: 'success', texte: `Note « ${res.note.fichier ?? fichier.name} » importée et analysée.` })
      notesReq.recharger()
      selectionnerNote(res.note)
    } catch (err) {
      setMessageNote({ tone: 'danger', texte: (err as Error).message })
    } finally {
      setActionNoteEnCours(false)
    }
  }

  async function gererCreationNote(e: FormEvent) {
    e.preventDefault()
    if (!nouveauTexte.trim()) return
    setActionNoteEnCours(true)
    setMessageNote(null)
    try {
      const res = await api.creerNoteChantier({
        contenu_brut: nouveauTexte.trim(),
        client_nom: nouveauClient.trim() || null,
        source_type: 'texte',
      })
      setNouveauClient('')
      setNouveauTexte('')
      setAjoutNoteOuvert(false)
      setMessageNote({ tone: 'success', texte: `Nouvelle note pour ${res.note.client_nom} analysée.` })
      notesReq.recharger()
      selectionnerNote(res.note)
    } catch (err) {
      setMessageNote({ tone: 'danger', texte: (err as Error).message })
    } finally {
      setActionNoteEnCours(false)
    }
  }

  async function reanalyserNote() {
    if (!noteActive || noteActive.id <= 0) return
    setActionNoteEnCours(true)
    setMessageNote(null)
    try {
      const res = await api.analyserNoteChantier(noteActive.id)
      setMessageNote({ tone: 'success', texte: `Extraction relancée (${res.entites.methode_extraction ?? 'moteur NER'}).` })
      notesReq.recharger()
      selectionnerNote(res.note)
    } catch (err) {
      setMessageNote({ tone: 'danger', texte: (err as Error).message })
    } finally {
      setActionNoteEnCours(false)
    }
  }

  // Construction du payload exact attendu par POST /api/pre-devis/calculer
  const demande = useMemo<PreDevisDemande>(() => {
    const majorationsChantier: string[] = []
    if (acces) majorationsChantier.push(MAJ_ACCES)
    if (centre) majorationsChantier.push(MAJ_CENTRE)

    const lignesPayload: LigneDemande[] = lignes.map((l, idx) => {
      const majLigne = depose && idx === 0 ? [MAJ_DEPOSE] : []
      const coefNum = l.coef_marge_manuel.trim() ? Number(l.coef_marge_manuel.replace(',', '.')) : null
      const coefValide = coefNum !== null && Number.isFinite(coefNum) && coefNum > 1 && coefNum <= 5 ? coefNum : null
      const item: LigneDemande = {
        ref_produit: l.ref_produit,
        quantite: Math.max(1, l.quantite),
        majorations: majLigne,
      }
      if (l.logement_plus_2ans !== null) item.logement_plus_2ans = l.logement_plus_2ans
      if (l.local_pro !== null) item.local_pro = l.local_pro
      if (coefValide !== null) item.coef_marge_manuel = coefValide
      return item
    })

    const budgetNum = budgetCible.trim() ? Number(budgetCible.replace(',', '.')) : null
    const budgetValide = budgetNum !== null && Number.isFinite(budgetNum) && budgetNum > 0 ? budgetNum : null

    return {
      lignes: lignesPayload,
      majorations_chantier: majorationsChantier,
      logement_plus_2ans: logementPlus2Ans,
      local_pro: localPro,
      budget_cible_ttc: budgetValide,
      hors_catalogue: horsCatalogue,
    }
  }, [lignes, depose, acces, centre, logementPlus2Ans, localPro, budgetCible, horsCatalogue])

  const demandeJson = lignes.length > 0 ? JSON.stringify(demande) : ''

  const calcul = useApi<PreDevisChiffre | null>(
    () => (demandeJson ? api.calculerPreDevis(JSON.parse(demandeJson) as PreDevisDemande) : Promise.resolve(null)),
    [demandeJson],
  )
  const t = calcul.data

  const extraitsParRef = useMemo(() => {
    const map: Record<string, string> = {}
    for (const l of lignes) {
      if (l.extrait && !map[l.ref_produit]) {
        map[l.ref_produit] = l.extrait
      }
    }
    return map
  }, [lignes])

  const alertesBloquantes = t?.alertesBloquantes ?? []
  const alertesNonBloquantes = (t?.alertes ?? []).filter((a) => !alertesBloquantes.includes(a))
  const aBloquantes = alertesBloquantes.length > 0

  const toutCoche = controles.every((c) => coches[c.id])
  const valide = devis?.valide ?? false
  const etape = valide ? 4 : t ? 3 : 2

  const produitsCatalogue = produitsReq.data ?? []

  function modifierLigne(id: string, patch: Partial<LigneEditable>) {
    setLignes((prev) => prev.map((l) => (l.id === id ? { ...l, ...patch } : l)))
  }

  function ajouterLigne() {
    const premier = produitsCatalogue[0]?.ref ?? 'PVC-FEN-CONF-04'
    setLignes((prev) => [
      ...prev,
      {
        id: `ligne-${Date.now()}-${prev.length}`,
        ref_produit: premier,
        quantite: 1,
        logement_plus_2ans: null,
        local_pro: null,
        coef_marge_manuel: '',
      },
    ])
  }

  function supprimerLigne(id: string) {
    setLignes((prev) => (prev.length > 1 ? prev.filter((l) => l.id !== id) : prev))
  }

  function retirerHorsCatalogue(item: string) {
    setHorsCatalogue((prev) => prev.filter((x) => x !== item))
  }

  async function valider() {
    setEnvoi(true)
    setErreurEnvoi(null)
    try {
      const cree = await api.creerDevis(
        clientNom.trim() || 'Client à identifier',
        ville.trim(),
        objet.trim() || `Travaux de menuiserie — ${clientNom}`,
        demande,
      )
      setDevis(await api.validerDevis(cree.numero))
    } catch (e) {
      setErreurEnvoi((e as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  const entites = noteActive.entites_extraites ?? {}
  const fichierAffiche = noteActive.fichier || `note_${noteActive.id || '01'}.txt`
  const bienResume = [
    entites.type_bien && entites.type_bien !== 'non_precise' ? entites.type_bien.replace('_', ' ') : 'Logement',
    entites.annee_construction ? `${entites.annee_construction}` : null,
    entites.mixte_local_pro
      ? 'mixte habitation + local pro'
      : localPro
        ? 'local professionnel (TVA 20 %)'
        : logementPlus2Ans
          ? 'logement > 2 ans'
          : 'neuf / < 2 ans (TVA 20 %)',
  ]
    .filter(Boolean)
    .join(' · ')

  const contraintesAffichees = (entites.contraintes ?? []).map((c) => {
    if (c === 'depose_totale') return 'Dépose ancien dormant'
    if (c === 'etage_sans_ascenseur') return 'Accès étroit / étage sans ascenseur'
    if (c === 'hyper_centre_abf') return 'Hyper-centre / zone ABF'
    return c
  })

  return (
    <>
      <PageHeader
        eyebrow={devis ? `Devis · ${devis.numero}` : `Pré-devis · ${fichierAffiche.replace(/\.txt$/, '')}`}
        title={clientNom}
        description={`Chiffré par le moteur du backend à partir de ${fichierAffiche}. Chaque montant cite sa règle ou sa source : rien ne part chez le client sans votre validation.`}
        actions={
          <>
            <input
              ref={uploadNoteRef}
              type="file"
              accept=".txt,text/plain"
              style={{ display: 'none' }}
              onChange={gererUploadNote}
            />
            {devis ? (
              <Link to={`/pre-devis/${encodeURIComponent(devis.numero)}`} className="btn btn--secondary">
                <Pencil aria-hidden /> Modifier
              </Link>
            ) : (
              <button
                type="button"
                className="btn btn--secondary"
                disabled={valide}
                onClick={() => setEdition((v) => !v)}
              >
                <Pencil aria-hidden /> {edition ? 'Terminer' : 'Modifier'}
              </button>
            )}
            {devis ? (
              <Link to={`/devis/${encodeURIComponent(devis.numero)}`} className="btn btn--primary">
                <FileDown aria-hidden /> Voir le devis / PDF
              </Link>
            ) : (
              <button className="btn btn--primary" disabled title="Validez et enregistrez le devis pour générer le document">
                <FileDown aria-hidden /> Voir le devis / PDF
              </button>
            )}
          </>
        }
      />

      <div className="row between">
        <div className="tabs" role="tablist" aria-label="Notes de chantier">
          {listeNotes.map((n) => (
            <button
              key={n.id}
              type="button"
              role="tab"
              aria-selected={n.id === noteActive.id}
              className={n.id === noteActive.id ? 'tab active' : 'tab'}
              onClick={() => selectionnerNote(n)}
            >
              <span>{n.fichier ? n.fichier.replace(/\.txt$/, '') : `Note #${n.id}`}</span>
              <span className="muted">· {nomClientAffiche(n)}</span>
            </button>
          ))}
        </div>
        <div className="row">
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            disabled={actionNoteEnCours}
            onClick={() => uploadNoteRef.current?.click()}
          >
            <Upload aria-hidden /> Importer .txt
          </button>
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            disabled={actionNoteEnCours}
            onClick={() => setAjoutNoteOuvert((v) => !v)}
          >
            <Plus aria-hidden /> Nouvelle note
          </button>
        </div>
      </div>

      {messageNote && <Alert tone={messageNote.tone} title="Notes de chantier">{messageNote.texte}</Alert>}

      {ajoutNoteOuvert && (
        <Card title="Saisir une nouvelle note de chantier" icon={<NotebookPen aria-hidden />}>
          <form className="stack" onSubmit={gererCreationNote}>
            <div className="field">
              <label htmlFor="nouvelle-note-client">Client (optionnel, détecté automatiquement sinon)</label>
              <input
                id="nouvelle-note-client"
                className="input"
                type="text"
                placeholder="Ex. M. Durand — Angers"
                value={nouveauClient}
                onChange={(e) => setNouveauClient(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="nouvelle-note-texte">Texte brut de la visite ou transcription vocale</label>
              <textarea
                id="nouvelle-note-texte"
                className="input copilote__champ"
                rows={4}
                required
                placeholder="Ex. visite Durand : maison 1985, 2 fenêtres PVC 2v + 1 baie alu 240, dépose totale…"
                value={nouveauTexte}
                onChange={(e) => setNouveauTexte(e.target.value)}
              />
            </div>
            <div className="row">
              <button type="submit" className="btn btn--primary btn--sm" disabled={actionNoteEnCours || !nouveauTexte.trim()}>
                <ScanSearch aria-hidden /> {actionNoteEnCours ? 'Analyse…' : 'Enregistrer et analyser'}
              </button>
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                onClick={() => setAjoutNoteOuvert(false)}
              >
                Annuler
              </button>
            </div>
          </form>
        </Card>
      )}

      <ol className="stepper" aria-label="Avancement">
        {ETAPES.map((e, i) => (
          <li key={e} className={i < etape ? 'done' : i === etape ? 'current' : ''}>
            <span className="stepper__dot">{i < etape ? <Check aria-hidden /> : i + 1}</span>
            {e}
          </li>
        ))}
      </ol>

      <div className="grid grid--devis">
        <div className="stack">
          <Card
            title="Note de chantier"
            icon={<NotebookPen aria-hidden />}
            action={
              <div className="row">
                <Source>{fichierAffiche}</Source>
                {noteActive.id > 0 && (
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    disabled={actionNoteEnCours}
                    onClick={reanalyserNote}
                    title="Relancer l'extraction NER sur cette note"
                  >
                    <RefreshCw aria-hidden /> Analyser
                  </button>
                )}
              </div>
            }
          >
            <pre className="note-paper">{nettoyerContenuNote(noteActive.contenu_brut)}</pre>
          </Card>

          <Card
            title="Ce que le copilote a compris"
            icon={<ScanSearch aria-hidden />}
            flush
            action={
              <div className="row">
                <Badge tone={statutNote[noteActive.statut_note]?.tone ?? 'info'}>
                  {statutNote[noteActive.statut_note]?.label ?? noteActive.statut_note}
                </Badge>
                <Origine api={notesDepuisApi} />
              </div>
            }
          >
            <dl className="facts">
              <dt>Client</dt>
              <dd>{clientNom}</dd>
              <dt>Bien</dt>
              <dd>{bienResume}</dd>
              <dt>Ville</dt>
              <dd>
                {ville ? ville : <Badge tone="warning" plain>À confirmer</Badge>}
              </dd>
              <dt>Ouvrages</dt>
              <dd>
                {lignes.length > 0
                  ? lignes.map((l) => `${l.quantite} × ${l.ref_produit}`).join(', ')
                  : 'Aucun ouvrage catalogue détecté'}
              </dd>
              {contraintesAffichees.length > 0 && (
                <>
                  <dt>Contraintes</dt>
                  <dd>{contraintesAffichees.join(' · ')}</dd>
                </>
              )}
              {budgetCible && (
                <>
                  <dt>Budget cible</dt>
                  <dd className="num">{formatEur(Number(budgetCible.replace(',', '.')))} TTC</dd>
                </>
              )}
              {entites.facturation_echelonnee && (
                <>
                  <dt>Facturation</dt>
                  <dd>
                    <Badge tone="info" plain>Échelonnée demandée</Badge>
                  </dd>
                </>
              )}
            </dl>
            {((entites.zones_ombre && entites.zones_ombre.length > 0) || horsCatalogue.length > 0) && (
              <div style={{ padding: '0 var(--space-5) var(--space-5)' }} className="stack">
                {horsCatalogue.map((hc) => (
                  <Alert key={hc} tone="danger" title="Hors catalogue détecté">
                    {hc}
                    {edition && !valide && (
                      <>
                        {' '}
                        <button
                          type="button"
                          className="btn btn--ghost btn--sm"
                          onClick={() => retirerHorsCatalogue(hc)}
                        >
                          Retirer après chiffrage
                        </button>
                      </>
                    )}
                  </Alert>
                ))}
                {(entites.zones_ombre ?? []).map((z) => (
                  <Alert key={z} tone="warning" title="Point à vérifier">
                    {z}
                  </Alert>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="stack">
          {edition && !valide && (
            <Card title="Édition du pré-devis" icon={<Pencil aria-hidden />}>
              <div className="stack">
                <div className="grid grid--1-1">
                  <div className="field">
                    <label htmlFor="edit-client">Client</label>
                    <input
                      id="edit-client"
                      className="input"
                      value={clientNom}
                      onChange={(e) => setClientNom(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="edit-ville">Ville</label>
                    <input
                      id="edit-ville"
                      className="input"
                      placeholder="Ex. Angers"
                      value={ville}
                      onChange={(e) => setVille(e.target.value)}
                    />
                  </div>
                </div>
                <div className="grid grid--1-1">
                  <div className="field">
                    <label htmlFor="edit-objet">Objet du devis</label>
                    <input
                      id="edit-objet"
                      className="input"
                      value={objet}
                      onChange={(e) => setObjet(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="edit-budget">Budget cible TTC (€, optionnel)</label>
                    <input
                      id="edit-budget"
                      className="input"
                      type="number"
                      min="0"
                      step="50"
                      placeholder="Aucun plafond"
                      value={budgetCible}
                      onChange={(e) => setBudgetCible(e.target.value)}
                    />
                  </div>
                </div>
                <div className="row" style={{ gap: 'var(--space-5)' }}>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={logementPlus2Ans}
                      onChange={(e) => setLogementPlus2Ans(e.target.checked)}
                    />
                    Logement achevé &gt; 2 ans (global)
                  </label>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={localPro}
                      onChange={(e) => setLocalPro(e.target.checked)}
                    />
                    Local professionnel (TVA 20 % global)
                  </label>
                </div>

                <hr className="divider" />

                <div className="stack">
                  {lignes.map((l) => (
                    <div
                      key={l.id}
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'minmax(180px, 2fr) 72px 100px auto auto auto',
                        gap: 'var(--space-2)',
                        alignItems: 'center',
                      }}
                    >
                      <select
                        className="input"
                        aria-label="Produit catalogue"
                        value={l.ref_produit}
                        onChange={(e) => modifierLigne(l.id, { ref_produit: e.target.value })}
                      >
                        {produitsCatalogue.length > 0 ? (
                          produitsCatalogue.map((p) => (
                            <option key={p.ref} value={p.ref}>
                              {p.ref} — {p.designation}
                            </option>
                          ))
                        ) : (
                          <option value={l.ref_produit}>{l.ref_produit}</option>
                        )}
                      </select>
                      <input
                        className="input"
                        type="number"
                        min={1}
                        max={1000}
                        aria-label="Quantité"
                        value={l.quantite}
                        onChange={(e) => modifierLigne(l.id, { quantite: Math.max(1, Number(e.target.value) || 1) })}
                      />
                      <input
                        className="input"
                        type="number"
                        step="0.01"
                        min="1.01"
                        max="5"
                        aria-label="Coef marge manuel"
                        placeholder="Coef déf."
                        title="Coefficient de marge manuel (ex. 1.65)"
                        value={l.coef_marge_manuel}
                        onChange={(e) => modifierLigne(l.id, { coef_marge_manuel: e.target.value })}
                      />
                      <label className="check" title="Forcer TVA 20 % (local pro) sur cette ligne">
                        <input
                          type="checkbox"
                          checked={l.local_pro === true}
                          onChange={(e) => modifierLigne(l.id, { local_pro: e.target.checked ? true : null })}
                        />
                        <span>Pro 20 %</span>
                      </label>
                      <label className="check" title="Forcer logement < 2 ans (TVA 20 %) sur cette ligne">
                        <input
                          type="checkbox"
                          checked={l.logement_plus_2ans === false}
                          onChange={(e) => modifierLigne(l.id, { logement_plus_2ans: e.target.checked ? false : null })}
                        />
                        <span>&lt; 2 ans</span>
                      </label>
                      <button
                        type="button"
                        className="btn btn--ghost btn--sm"
                        disabled={lignes.length <= 1}
                        onClick={() => supprimerLigne(l.id)}
                        title="Supprimer cette ligne"
                      >
                        <Trash2 aria-hidden />
                      </button>
                    </div>
                  ))}
                  <div>
                    <button type="button" className="btn btn--secondary btn--sm" onClick={ajouterLigne}>
                      <Plus aria-hidden /> Ajouter un ouvrage
                    </button>
                  </div>
                </div>
              </div>
            </Card>
          )}

          <Card
            title="Chiffrage proposé"
            icon={<ClipboardList aria-hidden />}
            flush
            action={
              <div className="row">
                <Origine api />
                <Source>POST /api/pre-devis/calculer</Source>
              </div>
            }
          >
            {lignes.length === 0 ? (
              <div style={{ padding: 'var(--space-5)' }}>
                <Alert tone="info" title="Aucun ouvrage catalogue chiffré">
                  Cliquez sur « Modifier » pour ajouter des produits du catalogue à ce pré-devis.
                </Alert>
              </div>
            ) : (
              <>
                <EtatChargement chargement={calcul.chargement && !t} erreur={calcul.erreur} recharger={calcul.recharger} />
                {t && (
                  <div className="table-wrap" style={{ opacity: calcul.chargement ? 0.5 : 1, transition: 'opacity 150ms' }}>
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Qté</th>
                          <th>Désignation</th>
                          <th className="right">PU HT</th>
                          <th className="right">Total HT</th>
                          <th>TVA</th>
                        </tr>
                      </thead>
                      <tbody>
                        {t.lignes.map((l, idx) => (
                          <tr key={`${l.ref}-${idx}`}>
                            <td className="num">{l.quantite}</td>
                            <td>
                              <strong>{l.designation}</strong>
                              <div className="row" style={{ marginTop: 4 }}>
                                <Source>{l.ref}</Source>
                                <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>{l.source}</span>
                              </div>
                              {extraitsParRef[l.ref] && (
                                <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                                  Note : « {extraitsParRef[l.ref]} »
                                </div>
                              )}
                              {l.puVenteBrunoHt > 0 && (
                                <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                                  Tarif Bruno 38 % : {formatEur(l.puVenteBrunoHt)} · Marge réelle :{' '}
                                  <strong>{formatNombre(l.tauxMargeReellePct)} %</strong> (coef ×
                                  {formatNombre(l.coefMargeApplique)})
                                </div>
                              )}
                            </td>
                            <td className="right num">{formatEur(l.puVenteHt)}</td>
                            <td className="right num">{formatEur(l.totalFournitureHt)}</td>
                            <td>
                              <div className="stack" style={{ gap: 4 }} title={l.explicationTva}>
                                <Tva taux={l.tva} />
                                <Source rule>{l.regleTva}</Source>
                                {l.reservesTva.map((r) => (
                                  <span key={r} className="muted" style={{ fontSize: '11px' }}>
                                    Réserve : {r}
                                  </span>
                                ))}
                              </div>
                            </td>
                          </tr>
                        ))}
                        <tr className="row-pose">
                          <td className="num">1</td>
                          <td>
                            <strong>Pose et dépose</strong>
                            <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                              {formatNombre(t.heures)} h de pose, majorations comprises
                            </div>
                          </td>
                          <td className="right num">—</td>
                          <td className="right num">{formatEur(t.poseHt)}</td>
                          <td />
                        </tr>
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </Card>

          <div className="grid grid--1-1">
            <Card title="Majorations de pose" icon={<Wrench aria-hidden />}>
              <div className="stack">
                <label className="check">
                  <input type="checkbox" checked={depose} disabled={!!devis} onChange={(e) => setDepose(e.target.checked)} />
                  <span>
                    Dépose totale ancien dormant <strong>+25 %</strong>
                    <br />
                    <Source rule>{MAJ_DEPOSE}</Source>
                  </span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={acces} disabled={!!devis} onChange={(e) => setAcces(e.target.checked)} />
                  <span>
                    Accès difficile / étage sans ascenseur <strong>+15 %</strong>
                    <br />
                    <Source rule>{MAJ_ACCES}</Source> <Badge tone="warning" plain>Suggestion</Badge>
                  </span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={centre} disabled={!!devis} onChange={(e) => setCentre(e.target.checked)} />
                  <span>
                    Contraintes hyper-centre / ABF <strong>+10 %</strong>
                    <br />
                    <Source rule>{MAJ_CENTRE}</Source>
                  </span>
                </label>
              </div>
            </Card>

            <Card title="Totaux" className="totals">
              {t ? (
                <dl className="sum">
                  <dt>Fournitures HT</dt>
                  <dd className="num">{formatEur(t.fournitureHt)}</dd>
                  <dt>Pose et dépose HT</dt>
                  <dd className="num">{formatEur(t.poseHt)}</dd>
                  <dt>Total HT</dt>
                  <dd className="num">{formatEur(t.totalHt)}</dd>
                  {t.tva.map((v) => (
                    <Fragment key={v.taux}>
                      <dt>TVA {formatNombre(v.taux)} %</dt>
                      <dd className="num">{formatEur(v.montant)}</dd>
                    </Fragment>
                  ))}
                  <dt className="sum__total">Total TTC</dt>
                  <dd className="sum__total num">{formatEur(t.totalTtc)}</dd>
                </dl>
              ) : (
                <div className="empty">—</div>
              )}
            </Card>
          </div>

          {alertesBloquantes.map((a) => (
            <Alert key={a} tone="danger" title="Alerte bloquante (hors catalogue)">
              {a}
            </Alert>
          ))}

          {alertesNonBloquantes.map((a) => (
            <Alert
              key={a}
              tone="warning"
              title={a.toLowerCase().includes('budget') ? 'Budget client dépassé' : 'Accord fournisseur'}
            >
              {a}
            </Alert>
          ))}

          {t?.suggestionsEquivalents.map((s) => (
            <Alert key={s} tone="info" title="Équivalent partenaire actif">
              {s}
            </Alert>
          ))}

          {t && t.mentions.length > 0 && (
            <Card title="Mentions obligatoires du devis" icon={<ScrollText aria-hidden />}>
              <ul className="mentions">
                {t.mentions.map((m) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            </Card>
          )}

          <section className={valide ? 'card guard guard--ok' : 'card guard'}>
            <div className="guard__head">
              <ShieldCheck aria-hidden />
              <div>
                <h3>{valide ? `Devis ${devis!.numero} validé par Bruno` : 'Validation humaine obligatoire'}</h3>
                <p className="muted">
                  {valide ? (
                    <>
                      Enregistré en base au statut « Brouillon », validé ({formatEur(devis!.totalTtc)} TTC). Il apparaît dans la{' '}
                      <Link to="/pre-devis">liste des devis</Link> ·{' '}
                      <Link to={`/devis/${encodeURIComponent(devis!.numero)}`}>ouvrir le document client</Link>.
                    </>
                  ) : (
                    'Cochez chaque contrôle pour enregistrer et valider le devis.'
                  )}
                </p>
              </div>
            </div>
            {!valide && (
              <div className="guard__body">
                {controles.map((c) => (
                  <label key={c.id} className="check">
                    <input
                      type="checkbox"
                      checked={!!coches[c.id]}
                      onChange={(e) => setCoches({ ...coches, [c.id]: e.target.checked })}
                    />
                    {c.label}
                  </label>
                ))}
                {aBloquantes && (
                  <Alert tone="danger" title="Validation bloquée">
                    Résolvez ou retirez les ouvrages hors catalogue (via « Modifier ») avant de valider ce devis.
                  </Alert>
                )}
                {erreurEnvoi && <Alert tone="danger" title="Enregistrement impossible">{erreurEnvoi}</Alert>}
                <button
                  className="btn btn--primary"
                  disabled={!toutCoche || !t || envoi || aBloquantes}
                  onClick={valider}
                >
                  <Check aria-hidden /> {envoi ? 'Enregistrement…' : 'Valider et enregistrer le devis'}
                </button>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  )
}
