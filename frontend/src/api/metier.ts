// Modules métier : comptabilité (export du cabinet), factures fournisseurs scannées, planning des poses.
import type { MoisCompta, StatutPaiement } from '../data/types'
import { ApiError, requete } from './client'
import { signalerSiNonConnecte } from './auth'

export interface SyntheseCompta {
  serie_mensuelle: (MoisCompta & { mois_num: number })[]
  totaux: { facture_ht: number; encaisse_ht: number; achats_ht: number; reste_a_encaisser: number }
  tva_collectee: number
  tva_deductible: number
  solde_tva: number
  nb_mouvements: number
  marges_chantiers: {
    client: string
    ca_facture_ht: number
    cout_achats: number
    heures_prevues: number
    heures_reelles: number
    cout_mo_reelle: number
    marge_reelle_ht: number
    taux_marge_pct: number
  }[]
}

export interface FactureScannee {
  id: number
  fournisseur_nom: string
  numero_facture: string
  date_facture: string
  total_ht: number
  tva_20: number
  total_ttc: number
  statut_paiement: StatutPaiement
  mention_manuscrite: string
  chemin_scan: string
  calcul_juste: boolean
  ecart_accord_pct: number | null
  dans_compta: boolean
  /** export : saisie par le cabinet ; scan : passée au journal des achats depuis le scan ; null : hors compta. */
  comptabilisee: 'export' | 'scan' | null
  lignes: {
    ref_fournisseur_brute: string
    produit_ref_canonique: string | null
    designation: string
    quantite: number
    pu_ht_facture: number
    ecart_accord_ht: number | null
  }[]
}

export interface Pose {
  id: number
  affaire_id: number | null
  semaine: string
  jour: string
  equipe: string
  client_nom: string
  adresse: string
  ouvrage: string
  heures_prevues: number
  heures_reelles: number | null
  ecart_heures: number | null
  note_incident: string
}

export interface Planning {
  poses: Pose[]
  par_ouvrage: { ouvrage: string; poses: number; prevues: number; reelles: number; ecart_heures: number; ecart_pct: number; sav: number }[]
  resume: {
    total_poses: number
    poses_terminees: number
    sans_heures_reelles: number
    heures_prevues_totales: number
    heures_reelles_totales: number
    ecart_total_heures: number
    nb_incidents_sav: number
  }
}

async function envoyer<T>(chemin: string, fichier: File): Promise<T> {
  const corps = new FormData()
  corps.append('fichier', fichier, fichier.name)
  const r = await fetch(`/api${chemin}`, { method: 'POST', body: corps })
  if (!r.ok) {
    signalerSiNonConnecte(r.status, chemin)
    const detail = await r.json().catch(() => null)
    throw new ApiError(r.status, typeof detail?.detail === 'string' ? detail.detail : `Erreur ${r.status}`)
  }
  return r.json()
}

export const metier = {
  synthese: () => requete<SyntheseCompta>('/comptabilite/synthese'),
  importerCsv: (f: File) => envoyer<{ import: { lignes_importees: number; doublons_ignores: number } }>('/comptabilite/import-csv', f),
  factures: () => requete<FactureScannee[]>('/factures-fournisseurs'),
  scanner: (f: File) => envoyer<FactureScannee>('/factures-fournisseurs/scanner', f),
  planning: () => requete<Planning>('/crm/planning'),
}
