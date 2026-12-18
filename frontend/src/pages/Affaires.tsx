/** Pipeline des affaires (route /affaires) : kanban par phase, glisser-déposer, ou vue liste. */
import { useState, type DragEvent, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Columns3, FilePlus2, KanbanSquare, List, NotebookPen, Search, Trash2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader } from '../components/ui'
import { affaires as api, filtrerAffaires, montantSigne, PHASES, totalSigne, type Affaire, type Phase, type TypeClient } from '../api/affaires'
import { useApi } from '../api/useApi'
import { formatEurRond } from '../lib/format'
import { statutDevis } from '../lib/labels'

type Vue = 'kanban' | 'liste'
const CLE_VUE = 'pipeline.vue'

function vueEnregistree(): Vue {
  return localStorage.getItem(CLE_VUE) === 'liste' ? 'liste' : 'kanban'
}

/** Pipeline commercial. Le changement de phase s'affiche tout de suite, puis est confirmé par l'API. */
export function Affaires() {
  const liste = useApi(api.lister)
  const [erreur, setErreur] = useState<string | null>(null)
  const [creation, setCreation] = useState(false)
  const [vue, setVue] = useState<Vue>(vueEnregistree)
  const [recherche, setRecherche] = useState('')
  // Phase affichée tout de suite après un déplacement, en attendant la réponse de l'API.
  const [enCours, setEnCours] = useState<Record<number, Phase>>({})

  function choisirVue(v: Vue) {
    setVue(v)
    localStorage.setItem(CLE_VUE, v)
  }

  async function deplacer(a: Affaire, phase: Phase) {
    if (a.phase === phase) return
    setErreur(null)
    setEnCours((m) => ({ ...m, [a.id]: phase }))
    try {
      await api.changerPhase(a.id, phase)
      liste.recharger()
    } catch (e) {
      setErreur(`${a.client_nom} : ${(e as Error).message}`)
    } finally {
      setEnCours((m) => {
        const reste = { ...m }
        delete reste[a.id]
        return reste
      })
    }
  }

  async function supprimer(a: Affaire) {
    setErreur(null)
    try {
      await api.supprimer(a.id)
      liste.recharger()
    } catch (e) {
      setErreur(`${a.client_nom} : ${(e as Error).message}`)
      throw e
    }
  }

  const toutes = (liste.data ?? []).map((a) => (enCours[a.id] ? { ...a, phase: enCours[a.id] } : a))
  const visibles = filtrerAffaires(toutes, recherche)
  const enCoursNb = toutes.filter((a) => a.phase !== 'perdu' && a.phase !== 'signe').length
  const signe = totalSigne(toutes)

  return (
    <>
      <PageHeader
        eyebrow="Suivi commercial"
        title="Pipeline des affaires"
        description="Faites glisser une affaire d’une colonne à l’autre pour la faire avancer. Ouvrez la fiche client pour ajouter des notes et générer le devis."
        actions={
          <button className="btn btn--primary" onClick={() => setCreation((c) => !c)}>
            <FilePlus2 aria-hidden /> Nouvelle affaire
          </button>
        }
      />
      {erreur && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="danger" title="Action refusée">{erreur}</Alert>
        </div>
      )}
      {creation && (
        <NouvelleAffaire
          onCree={() => {
            setCreation(false)
            liste.recharger()
          }}
        />
      )}
      <Card
        title={
          <>
            Affaires en cours
            {liste.data && (
              <span className="pipeline__resume">
                {enCoursNb} en cours{signe > 0 && ` · ${formatEurRond(signe)} HT signés`}
              </span>
            )}
          </>
        }
        icon={<KanbanSquare aria-hidden />}
        action={
          <div className="pipeline__outils">
            <label className="pipeline__recherche">
              <Search aria-hidden />
              <input
                className="input input--sm"
                type="search"
                aria-label="Rechercher une affaire"
                placeholder="Client, objet, ville…"
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
              />
            </label>
            <div className="tabs" role="tablist" aria-label="Affichage du pipeline">
              <button role="tab" aria-selected={vue === 'kanban'} className={vue === 'kanban' ? 'tab active' : 'tab'} onClick={() => choisirVue('kanban')}>
                <Columns3 aria-hidden /> Kanban
              </button>
              <button role="tab" aria-selected={vue === 'liste'} className={vue === 'liste' ? 'tab active' : 'tab'} onClick={() => choisirVue('liste')}>
                <List aria-hidden /> Liste
              </button>
            </div>
          </div>
        }
      >
        <EtatChargement chargement={liste.chargement && !liste.data} erreur={liste.erreur} recharger={liste.recharger} />
        {liste.data && vue === 'kanban' && <Kanban affaires={visibles} onPhase={deplacer} onSupprimer={supprimer} />}
        {liste.data && vue === 'liste' && <ListeAffaires affaires={visibles} onPhase={deplacer} />}
      </Card>
    </>
  )
}

function Kanban({
  affaires,
  onPhase,
  onSupprimer,
}: {
  affaires: Affaire[]
  onPhase: (a: Affaire, p: Phase) => void
  onSupprimer: (a: Affaire) => Promise<void>
}) {
  const [glissee, setGlissee] = useState<Affaire | null>(null)
  const [cible, setCible] = useState<Phase | null>(null)

  function deposer(e: DragEvent, phase: Phase) {
    e.preventDefault()
    // L'identifiant voyage avec le glisser : on ne dépend pas d'un état React pas encore rendu.
    const id = Number(e.dataTransfer.getData('text/plain'))
    const affaire = affaires.find((a) => a.id === id) ?? glissee
    if (affaire) onPhase(affaire, phase)
    setGlissee(null)
    setCible(null)
  }

  return (
    <div className="kanban">
      {PHASES.map((p) => {
        const ici = affaires.filter((a) => a.phase === p.code)
        // seul le total des devis signés est un montant réel ; les autres phases n'ont que des estimations
        const signeIci = p.code === 'signe' ? totalSigne(ici) : 0
        const classes = ['kanban__col', `kanban__col--${p.code}`]
        if (glissee && cible === p.code && glissee.phase !== p.code) classes.push('kanban__col--cible')
        return (
          <section
            key={p.code}
            className={classes.join(' ')}
            aria-label={p.label}
            onDragOver={(e) => {
              if (!e.dataTransfer.types.includes('text/plain')) return
              e.preventDefault()
              e.dataTransfer.dropEffect = 'move'
              if (cible !== p.code) setCible(p.code)
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setCible(null)
            }}
            onDrop={(e) => deposer(e, p.code)}
          >
            <header className="kanban__head">
              <span>{p.label}</span>
              <span className="kanban__count">{ici.length}</span>
            </header>
            {signeIci > 0 && <span className="kanban__budget">{formatEurRond(signeIci)} HT signés</span>}
            {ici.map((a) => (
              <CarteAffaire
                key={a.id}
                affaire={a}
                glissee={glissee?.id === a.id}
                onDebut={() => setGlissee(a)}
                onFin={() => {
                  setGlissee(null)
                  setCible(null)
                }}
                onPhase={(ph) => onPhase(a, ph)}
                onSupprimer={() => onSupprimer(a)}
              />
            ))}
            {ici.length === 0 && <p className="kanban__vide">{glissee ? 'Déposer ici' : 'Aucune affaire'}</p>}
          </section>
        )
      })}
    </div>
  )
}

function CarteAffaire({
  affaire: a,
  glissee,
  onDebut,
  onFin,
  onPhase,
  onSupprimer,
}: {
  affaire: Affaire
  glissee: boolean
  onDebut: () => void
  onFin: () => void
  onPhase: (p: Phase) => void
  onSupprimer: () => Promise<void>
}) {
  const [confirmation, setConfirmation] = useState(false)
  const [enCours, setEnCours] = useState(false)

  async function confirmer() {
    setEnCours(true)
    try {
      await onSupprimer()
    } catch {
      // le refus est affiché en haut de la page ; la carte reste
      setConfirmation(false)
      setEnCours(false)
    }
  }

  return (
    <article
      className={glissee ? 'deal deal--glissee' : 'deal'}
      aria-label={`${a.client_nom} — ${a.titre}`}
      draggable
      onDragStart={(e) => {
        e.dataTransfer.effectAllowed = 'move'
        e.dataTransfer.setData('text/plain', String(a.id))
        onDebut()
      }}
      onDragEnd={onFin}
    >
      <div className="deal__haut">
        <Link to={`/clients/${a.client_id}`} className="deal__client" draggable={false}>
          {a.client_nom}
        </Link>
        <MontantCarte affaire={a} />
      </div>
      <span className="deal__titre" title={a.titre}>
        {a.titre}
      </span>
      <div className="deal__meta">
        {a.ville && <span>{a.ville}</span>}
        <span title={`${a.nb_notes} note${a.nb_notes > 1 ? 's' : ''}`}>
          <NotebookPen aria-hidden /> {a.nb_notes}
        </span>
        {a.devis_numero && a.devis_statut && (
          <Link to={`/devis/${a.devis_numero}`} className="deal__devis" draggable={false}>
            <Badge tone={statutDevis[a.devis_statut].tone}>{statutDevis[a.devis_statut].label}</Badge>
          </Link>
        )}
        <SelectPhase phase={a.phase} onPhase={onPhase} className="deal__phase" />
        <button
          type="button"
          className="deal__suppr"
          aria-label="Supprimer l’affaire"
          title="Supprimer l’affaire"
          draggable={false}
          onClick={() => setConfirmation(true)}
        >
          <Trash2 aria-hidden />
        </button>
      </div>
      {confirmation && (
        <div className="deal__confirmer">
          <span>Supprimer cette affaire ?</span>
          <button
            type="button"
            className="btn btn--danger btn--sm"
            aria-label="Confirmer la suppression"
            onClick={confirmer}
            disabled={enCours}
          >
            Confirmer
          </button>
          <button type="button" className="btn btn--ghost btn--sm" onClick={() => setConfirmation(false)} disabled={enCours}>
            Annuler
          </button>
        </div>
      )}
    </article>
  )
}

function MontantCarte({ affaire: a }: { affaire: Affaire }) {
  const signe = montantSigne(a)
  if (signe !== null) {
    return (
      <span className="deal__budget deal__budget--signe" title="Montant HT du devis signé">
        {formatEurRond(signe)}
      </span>
    )
  }
  if (a.budget_ht === null) return null
  return (
    <span className="deal__budget" title="Budget évoqué dans les notes (estimation)">
      ~{formatEurRond(a.budget_ht)}
    </span>
  )
}

function SelectPhase({ phase, onPhase, className }: { phase: Phase; onPhase: (p: Phase) => void; className?: string }) {
  return (
    <select
      className={['input input--sm', className].filter(Boolean).join(' ')}
      aria-label="Phase"
      title="Changer de phase"
      value={phase}
      onChange={(e) => onPhase(e.target.value as Phase)}
    >
      {PHASES.map((p) => (
        <option key={p.code} value={p.code}>
          {p.label}
        </option>
      ))}
    </select>
  )
}

const ORDRE_PHASE = Object.fromEntries(PHASES.map((p, i) => [p.code, i])) as Record<Phase, number>

function ListeAffaires({ affaires, onPhase }: { affaires: Affaire[]; onPhase: (a: Affaire, p: Phase) => void }) {
  const triees = [...affaires].sort(
    (x, y) => ORDRE_PHASE[x.phase] - ORDRE_PHASE[y.phase] || x.client_nom.localeCompare(y.client_nom, 'fr'),
  )
  if (triees.length === 0) return <p className="kanban__vide">Aucune affaire</p>
  return (
    <div className="table-wrap">
      <table className="table table--compacte" aria-label="Affaires">
        <thead>
          <tr>
            <th>Client</th>
            <th>Objet</th>
            <th>Ville</th>
            <th className="right">Budget HT</th>
            <th>Phase</th>
            <th>Devis</th>
            <th className="right">Notes</th>
          </tr>
        </thead>
        <tbody>
          {triees.map((a) => (
            <tr key={a.id}>
              <td>
                <Link to={`/clients/${a.client_id}`} className="deal__client">
                  {a.client_nom}
                </Link>
              </td>
              <td>{a.titre}</td>
              <td>{a.ville || '—'}</td>
              <td className="right">{a.budget_ht !== null ? formatEurRond(a.budget_ht) : '—'}</td>
              <td>
                <SelectPhase phase={a.phase} onPhase={(p) => onPhase(a, p)} />
              </td>
              <td>
                {a.devis_numero && a.devis_statut ? (
                  <Link to={`/devis/${a.devis_numero}`}>
                    <Badge tone={statutDevis[a.devis_statut].tone}>
                      {a.devis_numero} · {statutDevis[a.devis_statut].label}
                    </Badge>
                  </Link>
                ) : (
                  '—'
                )}
              </td>
              <td className="right">{a.nb_notes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function NouvelleAffaire({ onCree }: { onCree: () => void }) {
  const [client, setClient] = useState('')
  const [type, setType] = useState<TypeClient>('particulier')
  const [titre, setTitre] = useState('')
  const [ville, setVille] = useState('')
  const [erreur, setErreur] = useState<string | null>(null)

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    try {
      await api.creer({ client_nom: client.trim(), type_client: type, titre: titre.trim(), ville: ville.trim() })
      onCree()
    } catch (err) {
      setErreur((err as Error).message)
    }
  }

  return (
    <div style={{ marginBottom: 'var(--space-4)' }}>
      <Card title="Nouvelle affaire">
        <form className="form-ligne" onSubmit={envoyer}>
          <div className="field">
            <label htmlFor="na-client">Client</label>
            <input id="na-client" className="input" required value={client} onChange={(e) => setClient(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="na-type">Type</label>
            <select id="na-type" className="input" value={type} onChange={(e) => setType(e.target.value as TypeClient)}>
              <option value="particulier">Particulier</option>
              <option value="sci">SCI</option>
              <option value="collectivite">Collectivité</option>
              <option value="pro">Professionnel</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="na-titre">Objet</label>
            <input id="na-titre" className="input" required value={titre} onChange={(e) => setTitre(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="na-ville">Ville</label>
            <input id="na-ville" className="input" value={ville} onChange={(e) => setVille(e.target.value)} />
          </div>
          <button className="btn btn--primary" type="submit">
            Créer
          </button>
        </form>
        {erreur && <Alert tone="danger" title="Création refusée">{erreur}</Alert>}
      </Card>
    </div>
  )
}
