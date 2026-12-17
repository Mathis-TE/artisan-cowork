// Suivi commercial : pipeline des affaires, fiches clients et notes de chantier.
import type { StatutDevis } from '../data/types'
import { ApiError, requete } from './client'
import { signalerSiNonConnecte } from './auth'

export type Phase = 'contact' | 'visite' | 'devis_a_faire' | 'devis_envoye' | 'signe' | 'perdu'
export type OrigineNote = 'saisie' | 'fichier' | 'photo' | 'vocal'
export type TypeClient = 'particulier' | 'sci' | 'collectivite' | 'pro'

export const PHASES: { code: Phase; label: string }[] = [
  { code: 'contact', label: 'Premier contact' },
  { code: 'visite', label: 'Visite' },
  { code: 'devis_a_faire', label: 'Devis à faire' },
  { code: 'devis_envoye', label: 'Devis envoyé' },
  { code: 'signe', label: 'Signé' },
  { code: 'perdu', label: 'Perdu' },
]

export const ORIGINES: Record<OrigineNote, string> = {
  saisie: 'Saisie',
  fichier: 'Fichier texte',
  photo: 'Photo',
  vocal: 'Vocal',
}

/** Contexte du chantier : null veut dire « inconnu », à demander à Bruno. */
export interface Contexte {
  logement_plus_2ans: boolean | null
  local_pro: boolean | null
  etage: number | null
  sans_ascenseur: boolean | null
  acces_difficile: boolean | null
  zone_abf: boolean | null
  depose_integrale: boolean | null
  annee_construction: number | null
}

export const CHAMPS_CONTEXTE: { champ: keyof Contexte; label: string }[] = [
  { champ: 'logement_plus_2ans', label: 'Logement de plus de 2 ans' },
  { champ: 'local_pro', label: 'Local professionnel' },
  { champ: 'annee_construction', label: 'Année de construction' },
  { champ: 'etage', label: 'Étage' },
  { champ: 'sans_ascenseur', label: 'Sans ascenseur' },
  { champ: 'acces_difficile', label: 'Accès difficile' },
  { champ: 'zone_abf', label: 'Zone ABF / hyper-centre' },
  { champ: 'depose_integrale', label: 'Dépose intégrale' },
]

export const libelleContexte = (v: boolean | number | null): string =>
  v === null ? 'à préciser' : typeof v === 'boolean' ? (v ? 'oui' : 'non') : String(v)

export interface Affaire extends Contexte {
  id: number
  client_id: number
  client_nom: string
  titre: string
  adresse: string
  ville: string
  phase: Phase
  budget_ht: number | null
  echeance: string
  nb_notes: number
  devis_numero: string | null
  devis_statut: StatutDevis | null
  devis_total_ht: string | number | null // total HT du dernier devis : le prix réel une fois signé
}

export interface Note {
  id: number
  affaire_id: number
  origine: OrigineNote
  texte: string
  fichier: string | null
  cree_le: string
}

export interface DevisResume {
  numero: string
  date_emission: string
  statut: StatutDevis
  total_ht: string
  total_ttc: string
  valide_par_bruno: boolean
}

export interface AffaireDetail extends Affaire {
  notes: Note[]
  devis: DevisResume[]
}

export interface ClientDetail {
  id: number
  nom: string
  type_client: TypeClient
  telephone: string
  email: string
  affaires: Affaire[]
}

export interface NouvelleAffaire {
  client_nom: string
  type_client: TypeClient
  titre: string
  ville: string
}

const json = (methode: string, corps: unknown): RequestInit => ({ method: methode, body: JSON.stringify(corps) })

export const affaires = {
  lister: () => requete<Affaire[]>('/affaires'),
  detail: (id: number) => requete<AffaireDetail>(`/affaires/${id}`),
  creer: (a: NouvelleAffaire) => requete<Affaire>('/affaires', json('POST', a)),
  changerPhase: (id: number, phase: Phase) => requete<Affaire>(`/affaires/${id}/phase`, json('PATCH', { phase })),
  modifierContexte: (id: number, champs: Partial<Contexte>) =>
    requete<Affaire>(`/affaires/${id}/contexte`, json('PATCH', champs)),
  /** Refusée (409) si un devis de l'affaire est parti chez le client. */
  supprimer: (id: number) => requete<void>(`/affaires/${id}`, { method: 'DELETE' }),
  client: (id: number) => requete<ClientDetail>(`/clients/${id}`),
  ajouterNote: (id: number, texte: string, origine: OrigineNote, fichier?: string) =>
    requete<Note>(`/affaires/${id}/notes`, json('POST', { texte, origine, fichier: fichier ?? null })),
  modifierNote: (id: number, texte: string) => requete<Note>(`/notes/${id}`, json('PUT', { texte })),
  supprimerNote: (id: number) => requete<void>(`/notes/${id}`, { method: 'DELETE' }),
}

// ---------- Devis assisté ----------
type Dec = string

export interface LigneExtraite {
  ref: string
  quantite: number
  justification: string
  doute: string | null
  // saisis par Bruno à la revue (jamais par le copilote) ; absent ou null : valeur du catalogue
  pu_vente_ht?: Dec | number | null
  temps_pose_h?: Dec | number | null
  manuelle?: boolean
}

/** Ce que le copilote a lu dans les notes (renvoyé tel quel au recalcul, pour ne pas rappeler le modèle). */
export interface Extraction {
  lignes: LigneExtraite[]
  a_chiffrer_plus_tard: string[]
  questions: string[]
  methode: 'llm' | 'secours'
  [champ: string]: unknown
}

export interface LigneChiffree {
  ref_produit: string
  designation: string
  quantite: number
  pu_vente_ht: Dec
  total_fourniture_ht: Dec
  heures_pose: Dec
  total_pose_ht: Dec
  taux_tva: Dec
  code_regle_tva: string
  explication_tva: string
  majorations: string[]
  source_catalogue: string
  pu_catalogue_ht?: Dec | null
  temps_pose_unitaire_h?: Dec | null // par unité, avant majorations
  temps_pose_catalogue_h?: Dec | null
}

export interface PreDevisDemande {
  lignes: { ref_produit: string; quantite: number; majorations: string[] }[]
  majorations_chantier: string[]
  logement_plus_2ans: boolean
  local_pro: boolean
}

export interface Brouillon {
  extraction: Extraction
  contexte: Contexte
  justifications: Partial<Record<keyof Contexte, string>>
  questions_contexte: { champ: 'logement_plus_2ans' | 'local_pro'; question: string }[]
  points_a_verifier: string[]
  a_chiffrer_plus_tard: string[]
  pre_devis_in: PreDevisDemande | null
  chiffrage: {
    lignes: LigneChiffree[]
    fourniture_ht: Dec
    pose_ht: Dec
    total_ht: Dec
    tva: { taux: Dec; base: Dec; montant: Dec }[]
    total_ttc: Dec
    mentions_obligatoires: string[]
    alertes: string[]
  } | null
  tva_bloquee: boolean
  alertes: string[]
  sources: string[]
}

export const devisAssiste = {
  brouillon: (
    affaireId: number,
    notesIds: number[],
    complement: string,
    reponses?: Partial<Contexte>,
    extraction?: Extraction,
  ) =>
    requete<Brouillon>(
      `/affaires/${affaireId}/brouillon-devis`,
      json('POST', { notes_ids: notesIds, complement, reponses: reponses ?? null, extraction: extraction ?? null }),
    ),
  valider: (affaireId: number, preDevis: PreDevisDemande, notesIds: number[], objet: string, contexte: Partial<Contexte>) =>
    requete<{ numero: string }>(
      `/affaires/${affaireId}/devis`,
      json('POST', { pre_devis: preDevis, notes_ids: notesIds, objet, contexte }),
    ),
}

// ---------- Modifications de Bruno à la revue ----------
/** Ce que Bruno a changé sur une ligne. Absent : inchangé ; null : revenir à la valeur du catalogue. */
export interface ModifLigne {
  quantite?: number
  pu_vente_ht?: number | null
  temps_pose_h?: number | null
  manuelle?: boolean // ligne ajoutée par Bruno
}

/** Gardées d'une génération à l'autre : « Relancer le copilote » ne les efface pas. */
export interface Modifications {
  lignes: Record<string, ModifLigne>
  retirees: string[]
}

export const AUCUNE_MODIFICATION: Modifications = { lignes: {}, retirees: [] }

export const estSansModification = (m: Modifications) => Object.keys(m.lignes).length === 0 && m.retirees.length === 0

export const JUSTIFICATION_MANUELLE = 'Ajoutée par Bruno'

/** Applique les modifications de Bruno à une extraction (celle du copilote ou la précédente). Le moteur recalcule
 * ensuite : le navigateur ne calcule aucun montant. */
export function appliquerModifications(e: Extraction, m: Modifications): Extraction {
  const lignes: LigneExtraite[] = e.lignes
    .filter((l) => !m.retirees.includes(l.ref))
    .map((l) => {
      const { manuelle, ...valeurs } = m.lignes[l.ref] ?? {}
      return { ...l, ...valeurs, manuelle: l.manuelle || !!manuelle }
    })
  for (const [ref, mod] of Object.entries(m.lignes)) {
    if (mod.manuelle && !m.retirees.includes(ref) && !lignes.some((l) => l.ref === ref)) {
      lignes.push({
        ref,
        quantite: mod.quantite ?? 1,
        justification: JUSTIFICATION_MANUELLE,
        doute: null,
        pu_vente_ht: mod.pu_vente_ht ?? null,
        temps_pose_h: mod.temps_pose_h ?? null,
        manuelle: true,
      })
    }
  }
  return { ...e, lignes }
}

/** Ligne du tableau en cours de modification (les nombres restent du texte saisi : la virgule est acceptée). */
export interface LigneSaisie {
  ref: string
  designation: string
  quantite: string
  pu: string
  temps: string
  manuelle: boolean
}

export const lireNombre = (texte: string): number => Number(texte.trim().replace(/\s/g, '').replace(',', '.'))

/** Erreur de saisie à afficher, ou null si toutes les lignes sont valides. */
export function verifierSaisie(lignes: LigneSaisie[]): string | null {
  if (lignes.length === 0) return 'Le devis doit garder au moins une ligne.'
  for (const l of lignes) {
    const q = lireNombre(l.quantite)
    if (!Number.isInteger(q) || q <= 0 || q > 1000) return `${l.ref} : quantité entière entre 1 et 1000.`
    const pu = lireNombre(l.pu) // vide : prix du catalogue
    if (l.pu.trim() && (!Number.isFinite(pu) || pu <= 0)) return `${l.ref} : prix unitaire HT positif attendu.`
    const t = lireNombre(l.temps)
    if (l.temps.trim() && (!Number.isFinite(t) || t < 0)) return `${l.ref} : temps de pose positif ou nul attendu.`
  }
  return null
}

/** Compare la saisie aux lignes chiffrées et en déduit les nouvelles modifications. Un prix ou un temps égal à celui
 * du catalogue redevient « catalogue » (null). Renvoie aussi les références changées, à revérifier. */
export function modificationsDepuisSaisie(
  avant: Modifications,
  lignes: LigneChiffree[],
  saisie: LigneSaisie[],
): { modifications: Modifications; changees: string[] } {
  const res: Modifications = { lignes: { ...avant.lignes }, retirees: [...avant.retirees] }
  const changees: string[] = []
  const gardees = new Set(saisie.map((s) => s.ref))
  for (const l of lignes) {
    if (!gardees.has(l.ref_produit)) {
      if (res.lignes[l.ref_produit]?.manuelle) delete res.lignes[l.ref_produit]
      else res.retirees.push(l.ref_produit)
    }
  }
  for (const s of saisie) {
    const l = lignes.find((x) => x.ref_produit === s.ref)
    const quantite = lireNombre(s.quantite)
    // vide ou égal au catalogue : null, la valeur du catalogue
    const saisi = (texte: string, ref?: Dec | null) =>
      !texte.trim() || (ref != null && lireNombre(texte) === Number(ref)) ? null : lireNombre(texte)
    const mod: ModifLigne = { ...res.lignes[s.ref] }
    if (!l) {
      res.retirees = res.retirees.filter((r) => r !== s.ref)
      res.lignes[s.ref] = { manuelle: true, quantite, pu_vente_ht: saisi(s.pu), temps_pose_h: saisi(s.temps) }
      changees.push(s.ref)
      continue
    }
    let change = false
    if (quantite !== l.quantite) {
      mod.quantite = quantite
      change = true
    }
    const pu = saisi(s.pu, l.pu_catalogue_ht)
    if ((pu ?? Number(l.pu_catalogue_ht)) !== Number(l.pu_vente_ht)) {
      mod.pu_vente_ht = pu
      change = true
    }
    const temps = saisi(s.temps, l.temps_pose_catalogue_h)
    if ((temps ?? Number(l.temps_pose_catalogue_h)) !== Number(l.temps_pose_unitaire_h)) {
      mod.temps_pose_h = temps
      change = true
    }
    if (change) {
      res.lignes[s.ref] = mod
      changees.push(s.ref)
    }
  }
  return { modifications: res, changees }
}

export const saisieDepuisLignes = (lignes: LigneChiffree[]): LigneSaisie[] =>
  lignes.map((l) => ({
    ref: l.ref_produit,
    designation: l.designation,
    quantite: String(l.quantite),
    pu: String(Number(l.pu_vente_ht)).replace('.', ','),
    temps: String(Number(l.temps_pose_unitaire_h ?? 0)).replace('.', ','),
    manuelle: false,
  }))

// ---------- Notes par photo et par la voix ----------
async function envoyerFichier(chemin: string, fichier: Blob, nom: string): Promise<{ texte: string; fichier: string }> {
  const corps = new FormData()
  corps.append('fichier', fichier, nom)
  const r = await fetch(`/api${chemin}`, { method: 'POST', body: corps })
  if (!r.ok) {
    signalerSiNonConnecte(r.status, chemin)
    const detail = await r.json().catch(() => null)
    throw new ApiError(r.status, typeof detail?.detail === 'string' ? detail.detail : `Erreur ${r.status}`)
  }
  return r.json()
}

export const medias = {
  lirePhoto: (affaireId: number, image: File) => envoyerFichier(`/affaires/${affaireId}/notes/photo`, image, image.name),
  transcrire: (affaireId: number, audio: Blob) => envoyerFichier(`/affaires/${affaireId}/notes/vocal`, audio, 'memo.webm'),
}

const sansAccent = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()

/** Affaires dont le client, l'objet ou la ville contient la recherche (accents et casse ignorés). */
export function filtrerAffaires(liste: Affaire[], recherche: string): Affaire[] {
  const q = sansAccent(recherche.trim())
  if (!q) return liste
  return liste.filter((a) => sansAccent(`${a.client_nom} ${a.titre} ${a.ville ?? ''}`).includes(q))
}

/** Montant HT d'une affaire signée : celui de son devis. Le budget des notes n'est qu'une estimation. */
export function montantSigne(a: Affaire): number | null {
  return a.phase === 'signe' && a.devis_total_ht != null ? Number(a.devis_total_ht) : null
}

/** Total HT des affaires signées, d'après leurs devis. */
export function totalSigne(liste: Affaire[]): number {
  return liste.reduce((s, a) => s + (montantSigne(a) ?? 0), 0)
}
