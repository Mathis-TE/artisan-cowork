import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Coffee, OctagonAlert, AlertTriangle, Info } from 'lucide-react'
import { Badge, EtatChargement, Origine, PageHeader, Source } from '../components/ui'
import { chargerAlertes, type AlerteAffichee } from '../api/alertes'
import { useApi } from '../api/useApi'
import type { Severite } from '../data/types'
import { formatDateLongue } from '../lib/format'
import { severite } from '../lib/labels'

const icones = { critique: OctagonAlert, moderee: AlertTriangle, info: Info }
const filtres: (Severite | 'toutes')[] = ['toutes', 'critique', 'moderee', 'info']

const DATE_BRIEF =
  (import.meta.env.VITE_DATE_DEMO as string | undefined)?.trim() || new Date().toISOString().slice(0, 10)

function cibleAlerte(a: AlerteAffichee): string {
  if (a.module === 'Partenariats') return '/partenariats'
  if (a.module === 'Comptabilité') return '/comptabilite'
  if (a.module === 'Devis') {
    if (a.api && a.id.startsWith('attestation-')) {
      const numero = a.id.slice('attestation-'.length)
      if (numero) return `/devis/${encodeURIComponent(numero)}`
    }
    return '/pre-devis'
  }
  if (a.module === 'CRM') {
    if (/note/i.test(a.source) || /note/i.test(a.titre)) return '/pre-devis/note-01'
    return '/'
  }
  if (a.module === 'Planning') return '/'
  return '/'
}

export function Alertes() {
  const navigate = useNavigate()
  const [filtre, setFiltre] = useState<Severite | 'toutes'>('toutes')
  const { data, chargement, erreur, recharger } = useApi(chargerAlertes)
  const alertes = data ?? []
  const liste = filtre === 'toutes' ? alertes : alertes.filter((a) => a.severite === filtre)
  const n = (s: Severite) => alertes.filter((a) => a.severite === s).length
  const critiques = alertes.filter((a) => a.severite === 'critique')

  return (
    <>
      <PageHeader
        eyebrow="Alertes & brief du matin"
        title="Ce qui mérite votre attention"
        description="Anomalies CRM, accords fournisseurs, avoirs attendus et dépassements de pose, triés par gravité."
      />

      <section className="brief">
        <Coffee aria-hidden />
        <div>
          <span className="eyebrow">Brief du {formatDateLongue(DATE_BRIEF)}</span>
          {data ? (
            <p>
              <strong>
                {critiques.length} point{critiques.length > 1 ? 's' : ''} bloquant{critiques.length > 1 ? 's' : ''}
              </strong>{' '}
              ce matin{critiques.length ? ` : ${critiques.map((a) => a.titre).join(' · ')}` : ''}.{' '}
              <strong>{n('moderee')}</strong> sujets à traiter et <strong>{n('info')}</strong> informations.
            </p>
          ) : (
            <p>Préparation du brief…</p>
          )}
        </div>
      </section>

      <EtatChargement chargement={chargement} erreur={erreur} recharger={recharger} />

      {data && (
        <>
          <div className="tabs" role="tablist" aria-label="Gravité">
            {filtres.map((f) => (
              <button
                key={f}
                type="button"
                role="tab"
                aria-selected={filtre === f}
                className={filtre === f ? 'tab active' : 'tab'}
                onClick={() => setFiltre(f)}
              >
                {f === 'toutes' ? `Toutes (${alertes.length})` : `${severite[f].label} (${n(f)})`}
              </button>
            ))}
          </div>

          <div className="stack">
            {liste.map((a) => {
              const Icon = icones[a.severite]
              return (
                <article key={a.id} className={`card alert-card alert-card--${severite[a.severite].tone}`}>
                  <Icon aria-hidden />
                  <div className="alert-card__main">
                    <div className="row">
                      <h3>{a.titre}</h3>
                      <Badge tone={severite[a.severite].tone}>{severite[a.severite].label}</Badge>
                      <Badge plain>{a.module}</Badge>
                      <Origine api={a.api} />
                    </div>
                    <p className="muted">{a.detail}</p>
                    <Source rule>{a.source}</Source>
                  </div>
                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    onClick={() => navigate(cibleAlerte(a))}
                  >
                    {a.action}
                  </button>
                </article>
              )
            })}
          </div>
        </>
      )}
    </>
  )
}
