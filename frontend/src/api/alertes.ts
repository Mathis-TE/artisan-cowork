/** Alertes du jour (page Alertes, tableau de bord, pastille du menu), calculées par le backend. */
import type { Alerte } from '../data/types'
import { api } from './client'

export interface AlerteAffichee extends Alerte {
  /** Page de l'application où traiter l'alerte. */
  lien: string
  /** true : calculée par l'API ; false : donnée de démonstration. */
  api: boolean
}

const actionParModule: Record<string, string> = {
  Partenariats: 'Renégocier',
  Devis: 'Voir les devis',
  Factures: 'Voir la facture',
  Planning: 'Revoir le temps de pose',
}

const ordre = { critique: 0, moderee: 1, info: 2 }

const pageParModule: Record<string, string> = {
  Devis: '/pre-devis',
  Partenariats: '/partenariats',
  Factures: '/factures',
  Planning: '/planning',
  Comptabilité: '/comptabilite',
}

/** Les alertes de devis portent leur numéro en fin d'identifiant (« devis-sans-reponse-D2026-101 »). */
export function lienAlerte(id: string, module: string): string {
  const devis = id.match(/D\d{4}-\d+$/)
  if (module === 'Devis' && devis) return `/devis/${devis[0]}`
  return pageParModule[module] ?? '/'
}

/** Alertes calculées par l'API depuis la base (accords, devis, factures scannées, planning). */
export async function chargerAlertes(): Promise<AlerteAffichee[]> {
  const venant = await api.alertes()
  const live: AlerteAffichee[] = venant.map((a) => ({
    ...a,
    module: a.module as Alerte['module'],
    action: a.id.startsWith('attestation-') ? 'Demander l’attestation' : (actionParModule[a.module] ?? 'Voir'),
    lien: lienAlerte(a.id, a.module),
    api: true,
  }))
  return live.sort((x, y) => ordre[x.severite] - ordre[y.severite])
}
