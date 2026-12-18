/** Contexte React de la session : qui est connecté et comment se déconnecter. Fourni par <Garde>. */
import { createContext, useContext } from 'react'

export interface ContexteSession {
  protection: boolean // faux : application ouverte (aucun mot de passe configuré)
  utilisateur: string | null
  deconnecter: () => Promise<void>
}

export const SessionContext = createContext<ContexteSession>({
  protection: false,
  utilisateur: null,
  deconnecter: async () => {},
})

/** Session courante, depuis n'importe quel composant. */
export const useSession = () => useContext(SessionContext)
