// Client de l'API back-end (FastAPI). Les routes sont relayées sous /api :
// par nginx dans Docker, par le proxy Vite en développement.
//
// Pydantic sérialise les Decimal en texte ("1470.00") : chaque réponse est
// convertie ici vers les types du front (src/data/types.ts).

import type {
  Accord,
  Attestation,
  Produit,
  Severite,
  StatutDevis,
  StatutNote,
  StatutPaiement,
  TauxTva,
} from '../data/types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function requete<T>(chemin: string, init?: RequestInit): Promise<T> {
  // Un envoi de fichier (FormData) fixe lui-même son Content-Type (multipart avec boundary).
  const json = !(init?.body instanceof FormData)
  const r = await fetch(`/api${chemin}`, {
    ...init,
    headers: { ...(json ? { 'Content-Type': 'application/json' } : {}), ...init?.headers },
  })
  if (r.status === 204) return undefined as T
  if (!r.ok) {
    const corps = await r.json().catch(() => null)
    const detail = typeof corps?.detail === 'string' ? corps.detail : `Erreur ${r.status}`
    throw new ApiError(r.status, detail)
  }
  return r.json() as Promise<T>
}

const n = (v: string | number | null | undefined): number => (v === null || v === undefined ? 0 : Number(v))

/** Date de démo optionnelle via VITE_DATE_DEMO (aucun forçage par défaut). */
const DATE_DEMO_VAL = (import.meta.env.VITE_DATE_DEMO as string | undefined)?.trim()
const DATE_QUERY = DATE_DEMO_VAL ? `?aujourdhui=${encodeURIComponent(DATE_DEMO_VAL)}` : ''

// ---------- Formats bruts renvoyés par l'API P0 ----------

type Dec = string | number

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
  prix_achat_net_ht?: Dec
  coef_marge_applique?: Dec
  pu_vente_bruno_ht?: Dec
  taux_marge_reelle_pct?: Dec
  reserves_tva?: string[]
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
  alertes_bloquantes?: string[]
  suggestions_equivalents?: string[]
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

// ---------- Types du front pour les réponses calculées P0 ----------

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
  prixAchatNetHt: number
  coefMargeApplique: number
  puVenteBrunoHt: number
  tauxMargeReellePct: number
  reservesTva: string[]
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
  alertesBloquantes: string[]
  suggestionsEquivalents: string[]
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
  logement_plus_2ans?: boolean | null
  local_pro?: boolean | null
  coef_marge_manuel?: number | null
}

export interface PreDevisDemande {
  lignes: LigneDemande[]
  majorations_chantier?: string[]
  logement_plus_2ans?: boolean
  local_pro?: boolean
  budget_cible_ttc?: number | null
  hors_catalogue?: string[]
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

// ---------- Types P1 (routes_metier.py) ----------

export interface OuvrageExtrait {
  ref_produit: string
  quantite: number
  extrait: string
  local_pro?: boolean | null
}

export interface EntitesNote {
  client?: string
  type_client?: string
  ville?: string
  date_visite?: string | null
  source_type?: string
  type_bien?: string
  annee_construction?: number | null
  logement_plus_2ans?: boolean
  local_pro?: boolean
  mixte_local_pro?: boolean
  etage?: number
  contraintes?: string[]
  ouvrages?: OuvrageExtrait[]
  hors_catalogue?: string[]
  zones_ombre?: string[]
  budget_cible_ttc?: number | null
  facturation_echelonnee?: boolean
  statut_suggere?: StatutNote
  methode_extraction?: string
}

export interface NoteChantierApi {
  id: number
  chantier_id: number | null
  fichier: string | null
  client_nom: string
  source_type: string
  contenu_brut: string
  entites_extraites: EntitesNote
  pre_devis_propose: PreDevisDemande | null
  statut_note: StatutNote
  created_at: string | null
}

export interface NotesChantierCompteurs {
  a_analyser: number
  pre_devis: number
  valide: number
  incomplete: number
  total: number
}

export interface NotesChantierListe {
  notes: NoteChantierApi[]
  compteurs: NotesChantierCompteurs
}

export interface NoteChantierCreatePayload {
  contenu_brut: string
  client_nom?: string | null
  source_type?: 'texte' | 'vocal' | 'upload'
  fichier?: string | null
  utiliser_llm?: boolean
}

export interface NoteChantierActionRes {
  note: NoteChantierApi
  entites: EntitesNote
  pre_devis_propose: PreDevisDemande | null
}

export interface PipelineItemApi {
  statut: StatutDevis
  nombre: number
  montant_ht: number
}

export interface DevisRecentCrmApi {
  numero: string
  date_emission: string | null
  client: string
  ville: string
  objet: string
  statut: StatutDevis
  nb_relances: number
  attestation_tva: Attestation
  total_ht: number
  total_ttc: number
  taux_tva_resume: number | null
  valide_par_bruno: boolean
  source_import: string | null
}

export interface CrmDashboardApi {
  devis_total: number
  en_cours: number
  taux_signature: number
  ca_signe_ht: number
  ca_encaisse_ht: number
  pipeline: PipelineItemApi[]
  notes_compteurs: NotesChantierCompteurs
  doublons_detectes: number
  devis_recents: DevisRecentCrmApi[]
}

export interface CrmClientChantierApi {
  id: number
  adresse: string | null
  ville: string
  annee_construction: number | null
  est_local_pro: boolean
  etage: number
  sans_ascenseur: boolean
  acces_difficile: boolean
  zone_abf: boolean
}

export interface CrmClientApi {
  id: number
  nom: string
  type_client: string
  telephone: string | null
  email: string | null
  nb_devis: number
  ca_signe_ht: number
  chantiers: CrmClientChantierApi[]
  devis: {
    numero: string
    date_emission: string | null
    objet: string
    statut: StatutDevis
    total_ht: number
    total_ttc: number
  }[]
  notes: {
    id: number
    fichier: string | null
    source_type: string
    statut_note: StatutNote
  }[]
  planning: {
    id: number
    semaine: string
    jour: string
    equipe: string
    ouvrage: string
    heures_prevues: number
    heures_reelles: number | null
    note_incident: string | null
  }[]
}

export interface CrmPlanningPoseApi {
  id: number
  devis_id: number | null
  semaine: string
  jour: string
  equipe: string
  client_nom: string
  adresse: string | null
  ouvrage: string
  heures_prevues: number
  heures_reelles: number | null
  ecart_heures: number | null
  note_incident: string | null
}

export interface CrmPlanningApi {
  poses: CrmPlanningPoseApi[]
  resume: {
    total_poses: number
    poses_terminees: number
    sans_heures_reelles: number
    heures_prevues_totales: number
    heures_reelles_totales: number
    ecart_total_heures: number
    nb_incidents_sav: number
  }
  par_ouvrage: {
    ouvrage: string
    poses: number
    prevues: number
    reelles: number
    ecart_heures: number
    ecart_pct: number
    sav: number
  }[]
}

export interface MoisComptaApi {
  mois: string
  mois_num: number
  facture: number
  encaisse: number
  achats: number
}

export interface MargeChantierApi {
  client: string
  ca_facture_ht: number
  ca_encaisse: number
  cout_achats: number
  heures_prevues: number
  heures_reelles: number
  cout_mo_reelle: number
  marge_reelle_ht: number
  taux_marge_pct: number
}

export interface ComptabiliteSyntheseApi {
  serie_mensuelle: MoisComptaApi[]
  totaux: {
    facture_ht: number
    encaisse_ht: number
    achats_ht: number
    reste_a_encaisser: number
  }
  tva_collectee: number
  tva_deductible: number
  solde_tva: number
  nb_mouvements: number
  marges_chantiers: MargeChantierApi[]
}

export interface ImportCsvComptaRes {
  fichier: string
  import: {
    lignes_importees: number
    doublons_ignores: number
    total_facture_ht: number
    total_encaisse_ht: number
    total_achats_ht: number
  }
  synthese: ComptabiliteSyntheseApi
}

export interface FactureFournisseurLigneApi {
  id: number
  ref_fournisseur_brute: string
  produit_ref_canonique: string | null
  designation: string
  quantite: number
  pu_ht_facture: number
  ecart_accord_ht: number | null
}

export interface FactureFournisseurApi {
  id: number
  fournisseur_id: number | null
  fournisseur_nom: string
  numero_facture: string
  date_facture: string | null
  total_ht: number
  tva_20: number
  total_ttc: number
  statut_paiement: StatutPaiement
  mention_manuscrite: string | null
  chemin_scan: string | null
  calcul_juste: boolean
  ecart_accord_pct: number | null
  dans_compta: boolean
  lignes: FactureFournisseurLigneApi[]
  methode_extraction?: string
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
    prixAchatNetHt: n(l.prix_achat_net_ht),
    coefMargeApplique: n(l.coef_marge_applique ?? 1),
    puVenteBrunoHt: n(l.pu_vente_bruno_ht),
    tauxMargeReellePct: n(l.taux_marge_reelle_pct),
    reservesTva: l.reserves_tva ?? [],
  })),
  fournitureHt: n(d.fourniture_ht),
  poseHt: n(d.pose_ht),
  heures: n(d.heures),
  totalHt: n(d.total_ht),
  tva: d.tva.map((t) => ({ taux: n(t.taux), base: n(t.base), montant: n(t.montant) })),
  totalTtc: n(d.total_ttc),
  mentions: d.mentions_obligatoires,
  alertes: d.alertes,
  alertesBloquantes: d.alertes_bloquantes ?? [],
  suggestionsEquivalents: d.suggestions_equivalents ?? [],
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
  // P0 Référentiel, Alertes, Pré-devis & Devis
  produits: () => requete<ProduitApi[]>('/produits').then((l) => l.map(versProduit)),
  accords: () => requete<AccordApi[]>(`/accords${DATE_QUERY}`).then((l) => l.map(versAccord)),
  alertes: () => requete<AlerteApi[]>(`/alertes${DATE_QUERY}`),
  devis: () => requete<DevisApi[]>('/devis').then((l) => l.map(versDevis)),
  calculerPreDevis: (demande: PreDevisDemande) =>
    requete<PreDevisApi>(`/pre-devis/calculer${DATE_QUERY}`, {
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
  validerDevis: (numero: string) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}/valider`, { method: 'POST' }).then(versDevis),
  changerStatutDevis: (numero: string, statut: StatutDevis) =>
    requete<DevisApi>(`/devis/${encodeURIComponent(numero)}/statut`, {
      method: 'PATCH',
      body: JSON.stringify({ statut }),
    }).then(versDevis),
  questionCopilote: (question: string, historique: MessageCopilote[]) =>
    requete<ReponseCopilote>(`/copilote/question${DATE_QUERY}`, {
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

  // P1 Notes de chantier
  notesChantier: () => requete<NotesChantierListe>('/notes-chantier'),
  creerNoteChantier: (payload: NoteChantierCreatePayload) =>
    requete<NoteChantierActionRes>('/notes-chantier', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  uploadNoteChantier: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return requete<NoteChantierActionRes>('/notes-chantier/upload', {
      method: 'POST',
      body: fd,
    })
  },
  analyserNoteChantier: (id: number) =>
    requete<NoteChantierActionRes>(`/notes-chantier/${id}/analyser`, { method: 'POST' }),

  // P1 CRM & Planning
  crmDashboard: () => requete<CrmDashboardApi>('/crm/dashboard'),
  crmClients: () => requete<CrmClientApi[]>('/crm/clients'),
  crmPlanning: () => requete<CrmPlanningApi>('/crm/planning'),

  // P1 Comptabilité & Factures fournisseurs
  comptabiliteSynthese: () => requete<ComptabiliteSyntheseApi>('/comptabilite/synthese'),
  importerCsvCompta: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return requete<ImportCsvComptaRes>('/comptabilite/import-csv', {
      method: 'POST',
      body: fd,
    })
  },
  facturesFournisseurs: () => requete<FactureFournisseurApi[]>('/factures-fournisseurs'),
  scannerFacture: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return requete<FactureFournisseurApi>('/factures-fournisseurs/scanner', {
      method: 'POST',
      body: fd,
    })
  },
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
