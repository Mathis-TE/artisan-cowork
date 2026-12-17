// Suivi commercial : pipeline des affaires, fiches clients et notes de chantier.
import type { StatutDevis } from '../data/types'
import { ApiError, requete } from './client'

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

// ---------- Notes par photo et par la voix ----------
async function envoyerFichier(chemin: string, fichier: Blob, nom: string): Promise<{ texte: string; fichier: string }> {
  const corps = new FormData()
  corps.append('fichier', fichier, nom)
  const r = await fetch(`/api${chemin}`, { method: 'POST', body: corps })
  if (!r.ok) {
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
