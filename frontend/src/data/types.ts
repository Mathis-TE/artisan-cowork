// Types alignés sur le modèle relationnel (docs/modelisation_et_architecture.md).
// Ils serviront de contrat avec l'API back-end.

export type StatutDevis =
  | 'brouillon'
  | 'a_refaire'
  | 'envoye'
  | 'en_attente'
  | 'relance'
  | 'signe'
  | 'perdu'

export type StatutNote = 'a_analyser' | 'pre_devis' | 'valide' | 'incomplete'

export type TauxTva = 5.5 | 10 | 20

export type Attestation = 'a_fournir' | 'fournie' | 'non_fournie' | 'non_applicable'

export type Severite = 'critique' | 'moderee' | 'info'

export interface Devis {
  numero: string
  date: string // ISO
  client: string
  ville: string
  objet: string
  montantHt: number
  tva: TauxTva
  statut: StatutDevis
  relances: number
  attestation: Attestation
}

export interface NoteChantier {
  id: string
  fichier: string
  client: string
  date: string
  source: 'texte' | 'vocal'
  statut: StatutNote
  extrait: string
  manques: string[]
}

export interface Accord {
  fournisseur: string
  actif: boolean
  remisePct: number
  dateFin: string | null
  produits: number
  note?: string
}

export interface Produit {
  ref: string
  categorie: string
  fournisseur: string
  designation: string
  dimensions: string
  prixAchatHt: number
  coefMarge: number
  tempsPoseH: number
  tauxHorairePose: number
  uw: number | null
  source: string
}

export type StatutPaiement = 'payee' | 'en_attente' | 'avoir_attendu'

export interface FactureFournisseur {
  numero: string
  fournisseur: string
  scan: string
  date: string
  totalHt: number
  statut: StatutPaiement
  mention?: string
  ecartAccord?: number
}

export interface MoisCompta {
  mois: string
  facture: number
  encaisse: number
  achats: number
}

export interface Alerte {
  id: string
  severite: Severite
  module: 'CRM' | 'Devis' | 'Partenariats' | 'Comptabilité' | 'Planning'
  titre: string
  detail: string
  source: string
  action: string
}
