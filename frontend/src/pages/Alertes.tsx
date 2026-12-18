/** Alertes & brief du matin (route /alertes), filtrables par sévérité. */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Coffee, OctagonAlert, AlertTriangle, Info } from 'lucide-react'
import { Badge, EtatChargement, Origine, PageHeader, Source } from '../components/ui'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { AUJOURDHUI } from '../data/demo'
import type { Severite } from '../data/types'
import { formatDateLongue } from '../lib/format'
import { severite } from '../lib/labels'

const icones = { critique: OctagonAlert, moderee: AlertTriangle, info: Info }
const filtres: (Severite | 'toutes')[] = ['toutes', 'critique', 'moderee', 'info']

/** Alertes du jour calculées par le backend, chacune avec un lien vers la page concernée. */
export function Alertes() {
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
        description="Calculées depuis la base : accords fournisseurs, devis sans réponse, factures scannées (avoirs, écarts de prix, totaux faux) et dérives des temps de pose, triées par gravité."
      />

      <section className="brief">
        <Coffee aria-hidden />
        <div>
          <span className="eyebrow">Brief du {formatDateLongue(AUJOURDHUI)}</span>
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
                      <Origine api={a.api} />
                    </div>
                    <p className="muted">{a.detail}</p>
                    <Source rule>{a.source}</Source>
                  </div>
                  <Link to={a.lien} className="btn btn--secondary btn--sm">
                    {a.action}
                  </Link>
                </article>
              )
            })}
          </div>
        </>
      )}
    </>
  )
}
