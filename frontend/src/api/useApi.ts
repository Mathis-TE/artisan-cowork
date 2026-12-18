/** Hook de chargement commun à toutes les pages : état de chargement, erreur et rechargement. */
import { useCallback, useEffect, useState } from 'react'

export interface EtatApi<T> {
  data: T | null
  erreur: string | null
  chargement: boolean
  recharger: () => void
}

/** Charge une ressource de l'API au montage du composant. */
export function useApi<T>(charger: () => Promise<T>, deps: unknown[] = []): EtatApi<T> {
  const [data, setData] = useState<T | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [chargement, setChargement] = useState(true)
  const [jeton, setJeton] = useState(0)

  useEffect(() => {
    let actif = true
    setChargement(true)
    charger()
      .then((d) => {
        if (actif) {
          setData(d)
          setErreur(null)
        }
      })
      .catch((e: Error) => actif && setErreur(e.message))
      .finally(() => actif && setChargement(false))
    return () => {
      actif = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, jeton])

  const recharger = useCallback(() => setJeton((j) => j + 1), [])
  return { data, erreur, chargement, recharger }
}
