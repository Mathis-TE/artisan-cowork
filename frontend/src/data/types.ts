// Types alignés sur le modèle relationnel (docs/modelisation_et_architecture.md).
// Ils serviront de contrat avec l'API back-end.

export type StatutDevis =
  | 'non_renseigne' // statut vide dans le suivi de Bruno (front uniquement)
  | 'brouillon'
  | 'a_refaire'
  | 'envoye'
  | 'en_attente'
  | 'relance'
  | 'signe'
  | 'perdu'

export type StatutNote = 'a_analyser' | 'pre_devis' | 'valide' | 'incomplete'

export type TauxTva = 5.5 | 10 | 20

export type Attestation = 'a_fournir' | 'fournie' | 'non_fournie' | 'non_applicable' | 'non_renseignee'

export type Severite = 'critique' | 'moderee' | 'info'

export interface Devis {
  numero: string
  numeroBrut: string // tel que saisi dans le suivi (« D2 », « 2026/7 »…)
  date: string | null // ISO ; null si absente de la source
  client: string
  ville: string
  objet: string
  montantHt: number
  tva: TauxTva | null // null : illisible dans le suivi (« ? », vide)
  statut: StatutDevis
  relances: number
  attestation: Attestation
  remarque: string | null
  origine: 'suivi' | 'pdf'
}

export interface NoteChantier {
  id: string
  fichier: string
  client: string
  date: string | null
  source: 'texte' | 'vocal'
  statut: StatutNote
  extrait: string
  manques: string[]
}

export interface Accord {
  id: number
  /** tel que saisi ; `actif` vaut faux aussi quand la date de fin est dépassée */
  accordActif: boolean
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

export type StatutPaiement = 'payee' | 'en_attente' | 'avoir_attendu' | 'non_indique'

export interface FactureFournisseur {
  numero: string
  fournisseur: string
  scan: string
  date: string
  totalHt: number
  totalTtc: number
  statut: StatutPaiement
  mention: string | null // annotation manuscrite ou tampon lu sur le scan
  lignes: number
  calculJuste: boolean // somme des lignes = total HT imprimé
  ecartTarifMaxPct: number | null // plus grand écart de PU vs « tarifs perso »
  dansCompta: boolean // n° de facture trouvé dans l'export comptable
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
  module: 'CRM' | 'Devis' | 'Partenariats' | 'Comptabilité' | 'Planning' | 'Factures'
  titre: string
  detail: string
  source: string
  action: string
}
