/** Petits composants d'interface réutilisés partout : badges, cartes, indicateurs, en-têtes de page, messages. */
import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, Info, Link2, OctagonAlert } from 'lucide-react'
import type { Tone } from '../lib/labels'
import { formatTva } from '../lib/format'

/** Pastille de statut colorée selon `tone`. */
export function Badge({ tone = 'neutral', plain, children }: { tone?: Tone; plain?: boolean; children: ReactNode }) {
  const cls = ['badge', tone !== 'neutral' && `badge--${tone}`, plain && 'badge--plain'].filter(Boolean).join(' ')
  return <span className={cls}>{children}</span>
}

/** Puce de traçabilité : cite la règle ou la source d'un chiffre. */
export function Source({ children, rule }: { children: ReactNode; rule?: boolean }) {
  return (
    <span className={rule ? 'source source--rule' : 'source'} title="Source">
      <Link2 aria-hidden />
      {children}
    </span>
  )
}

/** Taux de TVA affiché en badge. */
export function Tva({ taux }: { taux: number }) {
  const cls = taux === 5.5 ? 'tva--5' : taux === 10 ? 'tva--10' : 'tva--20'
  return <span className={`tva ${cls}`}>{formatTva(taux)}</span>
}

/** Carte avec titre facultatif, actions et contenu. */
export function Card({
  title,
  icon,
  action,
  flush,
  children,
  className,
}: {
  title?: ReactNode
  icon?: ReactNode
  action?: ReactNode
  flush?: boolean
  children: ReactNode
  className?: string
}) {
  return (
    <section className={['card', className].filter(Boolean).join(' ')}>
      {title && (
        <header className="card__header">
          <h3>
            {icon}
            {title}
          </h3>
          {action}
        </header>
      )}
      <div className={flush ? 'card__body card__body--flush' : 'card__body'}>{children}</div>
    </section>
  )
}

/** Indicateur chiffré du tableau de bord : libellé, valeur, unité et note de bas. */
export function Kpi({ label, value, unit, foot }: { label: string; value: ReactNode; unit?: string; foot?: ReactNode }) {
  return (
    <div className="card kpi">
      <span className="kpi__label">{label}</span>
      <span className="kpi__value">
        {value}
        {unit && <small>{unit}</small>}
      </span>
      {foot && <span className="kpi__foot">{foot}</span>}
    </div>
  )
}

/** En-tête commun des pages : surtitre, titre, description et actions. */
export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string
  title: string
  description?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="page-head">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="page-head__actions">{actions}</div>}
    </div>
  )
}

const alertIcons = {
  danger: OctagonAlert,
  warning: AlertTriangle,
  info: Info,
  success: CheckCircle2,
}

/** Message encadré (information, avertissement, erreur). */
export function Alert({
  tone,
  title,
  children,
}: {
  tone: keyof typeof alertIcons
  title: ReactNode
  children?: ReactNode
}) {
  const Icon = alertIcons[tone]
  return (
    <div className={`alert alert--${tone}`} role={tone === 'danger' ? 'alert' : undefined}>
      <Icon aria-hidden />
      <div>
        <strong>{title}</strong>
        {children && <p>{children}</p>}
      </div>
    </div>
  )
}

/** D'où viennent les données d'un bloc : l'API (base de données) ou les fichiers
 *  bruts de /data, lus par scripts/generer_donnees_demo.py (pas encore d'API). */
export function Origine({ api }: { api: boolean }) {
  return api ? (
    <Badge tone="success" plain>
      Base de données
    </Badge>
  ) : (
    <Badge plain>Fichiers sources</Badge>
  )
}

/** États de chargement et d'erreur d'un appel à l'API. */
export function EtatChargement({
  chargement,
  erreur,
  recharger,
}: {
  chargement: boolean
  erreur: string | null
  recharger?: () => void
}) {
  if (erreur)
    return (
      <div style={{ padding: 'var(--space-5)' }}>
        <Alert tone="danger" title="L'API ne répond pas">
          {erreur}. Vérifiez que le backend est lancé (docker compose ps).{' '}
          {recharger && (
            <button className="btn btn--secondary btn--sm" onClick={recharger}>
              Réessayer
            </button>
          )}
        </Alert>
      </div>
    )
  if (chargement) return <div className="empty">Chargement…</div>
  return null
}
