/** Protection de l'application par la connexion de Bruno. */
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { auth, EVENEMENT_SESSION_EXPIREE, evenementsSession, type Session } from '../api/auth'
import { SessionContext } from '../lib/session'
import { Connexion } from '../pages/Connexion'
import { EtatChargement } from './ui'

/** Affiche l'application à Bruno connecté, la page de connexion sinon. Une session expirée en plein travail
 * (un appel refusé en 401) ramène à la connexion. */
export function Garde({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [expiree, setExpiree] = useState(false)

  const lire = useCallback(
    () =>
      auth
        .session()
        .then(setSession)
        .catch((e: Error) => setErreur(e.message)),
    [],
  )
  const charger = () => {
    setErreur(null)
    lire()
  }

  useEffect(() => {
    lire()
  }, [lire])

  useEffect(() => {
    const surExpiration = () => {
      setExpiree(true)
      setSession((s) => (s ? { ...s, connecte: false, utilisateur: null } : s))
    }
    evenementsSession.addEventListener(EVENEMENT_SESSION_EXPIREE, surExpiration)
    return () => evenementsSession.removeEventListener(EVENEMENT_SESSION_EXPIREE, surExpiration)
  }, [])

  const deconnecter = useCallback(async () => {
    await auth.deconnecter()
    setExpiree(false)
    setSession((s) => (s ? { ...s, connecte: false, utilisateur: null } : s))
  }, [])

  if (!session) {
    return (
      <div className="connexion">
        <EtatChargement chargement={!erreur} erreur={erreur} recharger={charger} />
      </div>
    )
  }
  if (!session.connecte) {
    return (
      <Connexion
        expiree={expiree}
        onConnecte={() => {
          setExpiree(false)
          charger()
        }}
      />
    )
  }
  return (
    <SessionContext.Provider value={{ protection: session.protection, utilisateur: session.utilisateur, deconnecter }}>
      {children}
    </SessionContext.Provider>
  )
}
