import { useState } from 'react'
import { Coffee, OctagonAlert, AlertTriangle, Info } from 'lucide-react'
import { Badge, PageHeader, Source } from '../components/ui'
import { alertes, AUJOURDHUI } from '../data/mock'
import type { Severite } from '../data/types'
import { formatDateLongue } from '../lib/format'
import { severite } from '../lib/labels'

const icones = { critique: OctagonAlert, moderee: AlertTriangle, info: Info }
const filtres: (Severite | 'toutes')[] = ['toutes', 'critique', 'moderee', 'info']

export function Alertes() {
  const [filtre, setFiltre] = useState<Severite | 'toutes'>('toutes')
  const liste = filtre === 'toutes' ? alertes : alertes.filter((a) => a.severite === filtre)
  const n = (s: Severite) => alertes.filter((a) => a.severite === s).length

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
          <span className="eyebrow">Brief du {formatDateLongue(AUJOURDHUI)}</span>
          <p>
            <strong>{n('critique')} points bloquants</strong> ce matin : deux devis à 5,5 % sans attestation et l'accord Millet
            expiré. Les 4 accords K-Line, Deceuninck, Bubendorff et Somfy tombent dans <strong>16 jours</strong>. Une note vocale de M.
            Rouxel attend son analyse.
          </p>
        </div>
      </section>

      <div className="tabs" role="tablist" aria-label="Gravité">
        {filtres.map((f) => (
          <button key={f} role="tab" aria-selected={filtre === f} className={filtre === f ? 'tab active' : 'tab'} onClick={() => setFiltre(f)}>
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
                </div>
                <p className="muted">{a.detail}</p>
                <Source rule>{a.source}</Source>
              </div>
              <button className="btn btn--secondary btn--sm">{a.action}</button>
            </article>
          )
        })}
      </div>
    </>
  )
}
