/** Pastille d'état du backend, en bas du menu latéral. */
import { useEffect, useState } from 'react'

type Etat = 'verif' | 'ok' | 'ko'

const libelles: Record<Etat, string> = {
  verif: 'API : vérification…',
  ok: 'API connectée',
  ko: 'API injoignable',
}

/** Indique si le backend répond sur /api/health (vérifié toutes les 30 s). */
export function ApiStatus() {
  const [etat, setEtat] = useState<Etat>('verif')

  useEffect(() => {
    const verifier = () =>
      fetch('/api/health')
        .then((r) => setEtat(r.ok ? 'ok' : 'ko'))
        .catch(() => setEtat('ko'))
    verifier()
    const id = setInterval(verifier, 30_000)
    return () => clearInterval(id)
  }, [])

  const tone = etat === 'ok' ? 'success' : etat === 'ko' ? 'danger' : 'neutral'
  return (
    <span className={tone === 'neutral' ? 'badge' : `badge badge--${tone}`} role="status" title="Vérifié toutes les 30 s">
      {libelles[etat]}
    </span>
  )
}
