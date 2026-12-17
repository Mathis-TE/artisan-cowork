// Connexion de Bruno : l'API pose un cookie de session HttpOnly, que le navigateur renvoie seul à chaque appel
// (le front et l'API partagent la même origine). Le JavaScript ne lit jamais ce cookie.
import { requete } from './client'

export interface Session {
  connecte: boolean
  utilisateur: string | null
  protection: boolean // faux : aucun mot de passe configuré (local), l'application est ouverte
}

export const EVENEMENT_SESSION_EXPIREE = 'session-expiree'

/** Émet EVENEMENT_SESSION_EXPIREE quand l'API refuse un appel faute de session. */
export const evenementsSession = new EventTarget()

/** Un 401 hors des routes de connexion veut dire « session absente ou expirée » : retour à la page de connexion.
 * Un 401 sur /auth/connexion est un mot de passe faux, affiché par la page elle-même. */
export function signalerSiNonConnecte(status: number, chemin: string): void {
  if (status === 401 && !chemin.startsWith('/auth/')) evenementsSession.dispatchEvent(new Event(EVENEMENT_SESSION_EXPIREE))
}

const json = (corps: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(corps) })

export const auth = {
  session: () => requete<Session>('/auth/session'),
  connecter: (utilisateur: string, motDePasse: string) =>
    requete<void>('/auth/connexion', json({ utilisateur, mot_de_passe: motDePasse })),
  deconnecter: () => requete<void>('/auth/deconnexion', { method: 'POST' }),
}
