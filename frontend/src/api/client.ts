// Client de l'API back-end (FastAPI). Les routes sont relayées sous /api :
// par nginx dans Docker, par le proxy Vite en développement.
//
// Pydantic sérialise les Decimal en texte ("1470.00") : chaque réponse est
// convertie ici vers les types du front (src/data/types.ts).

import { AUJOURDHUI } from '../data/demo'
import { signalerSiNonConnecte } from './auth'
import type { Accord, Attestation, Produit, Severite, StatutDevis, TauxTva } from '../data/types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function requete<T>(chemin: string, init?: RequestInit): Promise<T> {
  const json = !(init?.body instanceof FormData) // un envoi de fichier fixe lui-même son Content-Type
  const r = await fetch(`/api${chemin}`, {
    ...init,
    headers: { ...(json ? { 'Content-Type': 'application/json' } : {}), ...init?.headers },
  })
  if (r.status === 204) return undefined as T
  if (!r.ok) {
    signalerSiNonConnecte(r.status, chemin)
    const corps = await r.json().catch(() => null)
    const detail =
      typeof corps?.detail === 'string'
        ? corps.detail
        : Array.isArray(corps?.detail) // refus de validation de FastAPI : liste de { loc, msg }
          ? corps.detail.map((e: { msg?: string }) => String(e.msg ?? '').replace(/^Value error, /, '')).join(' · ')
          : `Erreur ${r.status}`
    throw new ApiError(r.status, detail)
  }
  return r.json() as Promise<T>
}

const n = (v: string | number | null): number => (v === null ? 0 : Number(v))

/** La maquette se place au 15/12/2026 : on rejoue les alertes à cette date. */
const DATE_DEMO = `aujourdhui=${AUJOURDHUI}`

// ---------- Formats bruts renvoyés par l'API ----------

type Dec = string

interface ProduitApi {
  ref: string
  categorie: string
  fournisseur: string
  designation: string
  dimensions: string
  prix_achat_ht: Dec
  coef_marge: Dec
  temps_pose_h: Dec
  taux_horaire_pose: Dec
  uw: Dec | null
  source: string
}

interface AccordApi {
  id: number
  accord_actif: boolean
  fournisseur: string
  actif: boolean
  remise_pct: number
  date_fin: string | null
  produits: number
  note: string | null
}

export interface AlerteApi {
  id: string
  severite: Severite
  module: string
  titre: string
  detail: string
  source: string
}

interface LigneApi {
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

interface PreDevisApi {
  lignes: LigneApi[]
  fourniture_ht: Dec
  pose_ht: Dec
  heures: Dec
  total_ht: Dec
  tva: { taux: Dec; base: Dec; montant: Dec }[]
  total_ttc: Dec
  mentions_obligatoires: string[]
  alertes: string[]
}

interface DevisApi {
  numero: string
  date_emission: string
  client: string
  ville: string
  objet: string
  statut: StatutDevis
  nb_relances: number
  attestation_tva: Attestation
  total_ht: Dec
  total_ttc: Dec
  valide_par_bruno: boolean
  logement_plus_2ans: boolean
  local_pro: boolean
  origine?: string
  remarque?: string
}

interface LigneDevisApi {
  ref_produit: string
  designation: string
  categorie: string
  dimensions: string
  uw: Dec | null
  quantite: number
  pu_vente_ht: Dec
  total_fourniture_ht: Dec
  taux_horaire_pose: Dec
  heures_base: Dec
  montant_pose_base_ht: Dec
  majorations: string[]
  majoration: { codes: string[]; libelle: string; pct: Dec; heures: Dec; montant_ht: Dec } | null
  heures_pose: Dec
  total_pose_ht: Dec
  taux_tva: Dec
  code_regle_tva: string
}

interface DevisDetailApi extends DevisApi {
  lignes: LigneDevisApi[]
  fourniture_ht: Dec
  pose_ht: Dec
  heures: Dec
  tva: { taux: Dec; base: Dec; montant: Dec }[]
  mentions_obligatoires: string[]
}

// ---------- Types du front pour les réponses calculées ----------

export interface LigneChiffree {
  ref: string
  designation: string
  quantite: number
  puVenteHt: number
  totalFournitureHt: number
  heuresPose: number
  totalPoseHt: number
  tva: TauxTva
  regleTva: string
  explicationTva: string
  majorations: string[]
  source: string
}

export interface PreDevisChiffre {
  lignes: LigneChiffree[]
  fournitureHt: number
  poseHt: number
  heures: number
  totalHt: number
  tva: { taux: number; base: number; montant: number }[]
  totalTtc: number
  mentions: string[]
  alertes: string[]
}

export interface DevisEnregistre {
  numero: string
  date: string
  client: string
  ville: string
  objet: string
  statut: StatutDevis
  relances: number
  attestation: Attestation
  totalHt: number
  totalTtc: number
  valide: boolean
  logementPlus2ans: boolean
  localPro: boolean
  /** true : devis de l'historique importé du tableur de suivi (montant connu, pas de lignes). */
  historique: boolean
  remarque: string
}

export interface LigneDevis {
  ref: string
  designation: string
  categorie: string
  dimensions: string
  uw: number | null
  quantite: number
  puVenteHt: number
  totalFournitureHt: number
  tauxHoraire: number
  heuresBase: number
  poseBaseHt: number
  majorations: string[]
  majoration: { codes: string[]; libelle: string; pct: number; heures: number; montantHt: number } | null
  heuresPose: number
  totalPoseHt: number
  tva: TauxTva
  regleTva: string
}

export interface DevisDetail extends DevisEnregistre {
  lignes: LigneDevis[]
  fournitureHt: number
  poseHt: number
  heures: number
  tva: { taux: number; base: number; montant: number }[]
  mentions: string[]
}

export interface LigneDemande {
  ref_produit: string
  quantite: number
  majorations?: string[]
}

export interface PreDevisDemande {
  lignes: LigneDemande[]
  majorations_chantier?: string[]
  logement_plus_2ans?: boolean
  local_pro?: boolean
}

export interface RegleApi {
  code: string
  categorie: string
  condition: string
  seuil_technique: string
  taux_tva: number
  majoration_pose_pct: number
  mention_obligatoire: string
  source_reglementaire: string
}

// ---------- Copilote (question au référentiel) ----------

export interface MessageCopilote {
  role: 'user' | 'assistant'
  content: string
}

export interface AppelOutil {
  nom: string
  arguments: Record<string, unknown>
  resultat: Record<string, unknown> | null
  erreur: string | null
}

export interface ReponseCopilote {
  reponse: string
  /** Sources renvoyées par les outils réellement appelés (pas recopiées du texte du LLM). */
  sources: string[]
  outils: AppelOutil[]
  modele: string
  jetons: number
  /** Garde-fou serveur : ce que le texte affirme sans appui dans le graphe (règle inventée…). */
  alertes: string[]
}

// ---------- Devis vocal ----------

export interface TranscriptionVocale {
  transcription: string
  modele_stt: string
}

export interface DevisVocal {
  transcription: string
  modeleStt: string | null
  modeleLlm: string
  client: string
  ville: string
  objet: string
  lignes: { ref: string; designation: string; quantite: number; entendu: string }[]
  majorations: string[]
  logementPlus2ans: boolean
  localPro: boolean
  zonesOmbre: string[]
  /** null : aucun produit du catalogue reconnu, pas de devis créé. */
  devis: DevisEnregistre | null
}

interface DevisVocalApi {
  transcription: string
  modele_stt: string | null
  modele_llm: string
  client: string
  ville: string
  objet: string
  lignes: { ref_produit: string; designation: string; quantite: number; entendu: string }[]
  majorations_chantier: string[]
  logement_plus_2ans: boolean
  local_pro: boolean
  zones_ombre: string[]
  devis: DevisApi | null
}

// ---------- Conversions ----------

const versProduit = (p: ProduitApi): Produit => ({
  ref: p.ref,
  categorie: p.categorie,
  fournisseur: p.fournisseur,
  designation: p.designation,
  dimensions: p.dimensions,
  prixAchatHt: n(p.prix_achat_ht),
  coefMarge: n(p.coef_marge),
  tempsPoseH: n(p.temps_pose_h),
  tauxHorairePose: n(p.taux_horaire_pose),
  uw: p.uw === null ? null : n(p.uw),
  source: p.source,
})

const versAccord = (a: AccordApi): Accord => ({
  id: a.id,
  accordActif: a.accord_actif,
  fournisseur: a.fournisseur,
  actif: a.actif,
  remisePct: a.remise_pct,
  dateFin: a.date_fin,
  produits: a.produits,
  note: a.note ?? undefined,
})

const versPreDevis = (d: PreDevisApi): PreDevisChiffre => ({
  lignes: d.lignes.map((l) => ({
    ref: l.ref_produit,
    designation: l.designation,
    quantite: l.quantite,
    puVenteHt: n(l.pu_vente_ht),
    totalFournitureHt: n(l.total_fourniture_ht),
    heuresPose: n(l.heures_pose),
    totalPoseHt: n(l.total_pose_ht),
    tva: n(l.taux_tva) as TauxTva,
    regleTva: l.code_regle_tva,
    explicationTva: l.explication_tva,
    majorations: l.majorations,
    source: l.source_catalogue,
  })),
  fournitureHt: n(d.fourniture_ht),
  poseHt: n(d.pose_ht),
  heures: n(d.heures),
  totalHt: n(d.total_ht),
  tva: d.tva.map((t) => ({ taux: n(t.taux), base: n(t.base), montant: n(t.montant) })),
  totalTtc: n(d.total_ttc),
  mentions: d.mentions_obligatoires,
  alertes: d.alertes,
})

const versDevis = (d: DevisApi): DevisEnregistre => ({
  numero: d.numero,
  date: d.date_emission,
  client: d.client,
  ville: d.ville,
  objet: d.objet,
  statut: d.statut,
  relances: d.nb_relances,
  attestation: d.attestation_tva,
  totalHt: n(d.total_ht),
  totalTtc: n(d.total_ttc),
  valide: d.valide_par_bruno,
  logementPlus2ans: d.logement_plus_2ans,
  localPro: d.local_pro,
  historique: d.origine === 'suivi_excel',
  remarque: d.remarque ?? '',
})

const versDevisVocal = (d: DevisVocalApi): DevisVocal => ({
  transcription: d.transcription,
  modeleStt: d.modele_stt,
  modeleLlm: d.modele_llm,
  client: d.client,
  ville: d.ville,
  objet: d.objet,
  lignes: d.lignes.map((l) => ({ ref: l.ref_produit, designation: l.designation, quantite: l.quantite, entendu: l.entendu })),
  majorations: d.majorations_chantier,
  logementPlus2ans: d.logement_plus_2ans,
  localPro: d.local_pro,
  zonesOmbre: d.zones_ombre,
  devis: d.devis && versDevis(d.devis),
})

const versDevisDetail = (d: DevisDetailApi): DevisDetail => ({
  ...versDevis(d),
  lignes: d.lignes.map((l) => ({
    ref: l.ref_produit,
    designation: l.designation,
    categorie: l.categorie,
    dimensions: l.dimensions,
    uw: l.uw === null ? null : n(l.uw),
    quantite: l.quantite,
    puVenteHt: n(l.pu_vente_ht),
    totalFournitureHt: n(l.total_fourniture_ht),
    tauxHoraire: n(l.taux_horaire_pose),
    heuresBase: n(l.heures_base),
    poseBaseHt: n(l.montant_pose_base_ht),
    majorations: l.majorations,
    majoration: l.majoration && {
      codes: l.majoration.codes,
      libelle: l.majoration.libelle,
      pct: n(l.majoration.pct),
      heures: n(l.majoration.heures),
      montantHt: n(l.majoration.montant_ht),
    },
    heuresPose: n(l.heures_pose),
    totalPoseHt: n(l.total_pose_ht),
    tva: n(l.taux_tva) as TauxTva,
    regleTva: l.code_regle_tva,
  })),
  fournitureHt: n(d.fourniture_ht),
  poseHt: n(d.pose_ht),
  heures: n(d.heures),
  tva: d.tva.map((t) => ({ taux: n(t.taux), base: n(t.base), montant: n(t.montant) })),
  mentions: d.mentions_obligatoires,
})

// ---------- Appels ----------

export const api = {
  produits: () => requete<ProduitApi[]>('/produits').then((l) => l.map(versProduit)),
  accords: () => requete<AccordApi[]>(`/accords?${DATE_DEMO}`).then((l) => l.map(versAccord)),
  alertes: () => requete<AlerteApi[]>(`/alertes?${DATE_DEMO}`),
  devis: () => requete<DevisApi[]>('/devis').then((l) => l.map(versDevis)),
  calculerPreDevis: (demande: PreDevisDemande) =>
    requete<PreDevisApi>(`/pre-devis/calculer?${DATE_DEMO}`, {
      method: 'POST',
      body: JSON.stringify(demande),
    }).then(versPreDevis),
  devisDetail: (numero: string) =>
    requete<DevisDetailApi>(`/devis/${encodeURIComponent(numero)}`).then(versDevisDetail),
  creerDevis: (client: string, ville: string, objet: string, pre_devis: PreDevisDemande) =>
    requete<DevisApi>('/devis', {
      method: 'POST',
      body: JSON.stringify({ client, ville, objet, pre_devis }),
    }).then(versDevis),
  questionCopilote: (question: string, historique: MessageCopilote[]) =>
    requete<ReponseCopilote>(`/copilote/question?${DATE_DEMO}`, {
      method: 'POST',
      body: JSON.stringify({ question, historique }),
    }),
  modifierDevis: (numero: string, client: string, ville: string, objet: string, pre_devis: PreDevisDemande) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}`, {
      method: 'PUT',
      body: JSON.stringify({ client, ville, objet, pre_devis }),
    }).then(versDevis),
  supprimerDevis: (numero: string) =>
    requete<void>(`/devis/${encodeURIComponent(numero)}`, { method: 'DELETE' }),
  changerStatut: (numero: string, statut: StatutDevis) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}/statut`, {
      method: 'PATCH',
      body: JSON.stringify({ statut }),
    }).then(versDevis),
  changerAttestation: (numero: string, attestation_tva: Attestation) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}/attestation`, {
      method: 'PATCH',
      body: JSON.stringify({ attestation_tva }),
    }).then(versDevis),
  regles: () => requete<RegleApi[]>('/regles'),
  /** Étape 1 du devis vocal : Whisper transcrit le mémo. */
  transcrireMemo: (audio: Blob, nomFichier: string) => {
    const corps = new FormData()
    corps.append('audio', audio, nomFichier)
    return requete<TranscriptionVocale>('/vocal/transcrire', { method: 'POST', body: corps })
  },
  /** Étape 2 : un LLM rédige le pré-devis, le moteur le chiffre et l'enregistre en brouillon. */
  devisVocal: (transcription: string, modele_stt: string | null) =>
    requete<DevisVocalApi>('/vocal/devis', {
      method: 'POST',
      body: JSON.stringify({ transcription, modele_stt }),
    }).then(versDevisVocal),
  validerDevis: (numero: string) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}/valider`, { method: 'POST' }).then(versDevis),
}
