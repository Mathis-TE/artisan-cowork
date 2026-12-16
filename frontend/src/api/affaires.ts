// Suivi commercial : pipeline des affaires, fiches clients et notes de chantier.
import type { StatutDevis } from '../data/types'
import { requete } from './client'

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
