import type { Attestation, Severite, StatutDevis, StatutNote, StatutPaiement } from '../data/types'

export type Tone = 'neutral' | 'success' | 'warning' | 'danger' | 'info' | 'brand' | 'dark'

export const statutDevis: Record<StatutDevis, { label: string; tone: Tone }> = {
  non_renseigne: { label: 'Non renseigné', tone: 'neutral' },
  brouillon: { label: 'Brouillon', tone: 'neutral' },
  a_refaire: { label: 'À refaire', tone: 'warning' },
  envoye: { label: 'Envoyé', tone: 'info' },
  en_attente: { label: 'En attente', tone: 'brand' },
  relance: { label: 'Relancé', tone: 'warning' },
  signe: { label: 'Signé', tone: 'success' },
  perdu: { label: 'Perdu', tone: 'danger' },
}

export const statutNote: Record<StatutNote, { label: string; tone: Tone }> = {
  a_analyser: { label: 'À analyser', tone: 'info' },
  pre_devis: { label: 'Pré-devis généré', tone: 'brand' },
  valide: { label: 'Transformée en devis', tone: 'success' },
  incomplete: { label: 'Incomplète', tone: 'danger' },
}

export const attestation: Record<Attestation, { label: string; tone: Tone }> = {
  a_fournir: { label: 'À fournir', tone: 'warning' },
  fournie: { label: 'Fournie', tone: 'success' },
  non_fournie: { label: 'Non fournie', tone: 'danger' },
  non_applicable: { label: 'Non applicable', tone: 'neutral' },
  non_renseignee: { label: 'Non renseignée', tone: 'neutral' },
}

export const statutPaiement: Record<StatutPaiement, { label: string; tone: Tone }> = {
  payee: { label: 'Payée', tone: 'success' },
  en_attente: { label: 'En attente', tone: 'info' },
  avoir_attendu: { label: 'Avoir attendu', tone: 'warning' },
  non_indique: { label: 'Non indiqué', tone: 'neutral' },
}

export const severite: Record<Severite, { label: string; tone: Tone }> = {
  critique: { label: 'Critique', tone: 'danger' },
  moderee: { label: 'À traiter', tone: 'warning' },
  info: { label: 'Info', tone: 'info' },
}
