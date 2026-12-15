import { alertes as alertesDemo } from '../data/mock'
import type { Alerte } from '../data/types'
import { api } from './client'

export interface AlerteAffichee extends Alerte {
  /** true : calculée par l'API ; false : donnée de démonstration. */
  api: boolean
}

const actionParModule: Record<string, string> = {
  Partenariats: 'Renégocier',
  Devis: 'Demander l’attestation',
}

const ordre = { critique: 0, moderee: 1, info: 2 }

/** Alertes de l'API + alertes de démo pour les modules que l'API ne couvre pas encore. */
export async function chargerAlertes(): Promise<AlerteAffichee[]> {
  const venant = await api.alertes()
  const live: AlerteAffichee[] = venant.map((a) => ({
    ...a,
    module: a.module as Alerte['module'],
    action: actionParModule[a.module] ?? 'Voir',
    api: true,
  }))
  const demo: AlerteAffichee[] = alertesDemo.map((a) => ({ ...a, api: false }))
  return [...live, ...demo].sort((x, y) => ordre[x.severite] - ordre[y.severite] || Number(y.api) - Number(x.api))
}
