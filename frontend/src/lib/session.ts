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

export const useSession = () => useContext(SessionContext)
