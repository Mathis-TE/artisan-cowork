import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, Info, OctagonAlert } from 'lucide-react'
import type { Tone } from '../lib/labels'
import { formatTva } from '../lib/format'

export function Badge({ tone = 'neutral', plain, children }: { tone?: Tone; plain?: boolean; children: ReactNode }) {
  const cls = ['badge', tone !== 'neutral' && `badge--${tone}`, plain && 'badge--plain'].filter(Boolean).join(' ')
  return <span className={cls}>{children}</span>
}

export function Tva({ taux }: { taux: number }) {
  const cls = taux === 5.5 ? 'tva--5' : taux === 10 ? 'tva--10' : 'tva--20'
  return <span className={`tva ${cls}`}>{formatTva(taux)}</span>
}

const AVATAR_PALETTES = [
  { bg: '#fff0e8', fg: '#d94814', border: '#ffd8c4' },
  { bg: '#eaf2fb', fg: '#235fa1', border: '#cde0f7' },
  { bg: '#eaf6ef', fg: '#1d7548', border: '#c6e8d4' },
  { bg: '#f4eefc', fg: '#6b3fa0', border: '#dfd0f5' },
  { bg: '#fef4e2', fg: '#9e5d06', border: '#f8dfaf' },
]

/** Pastille d'initiales chaleureuse pour humaniser les tableaux CRM (style HubSpot / Recallo). */
export function ClientAvatar({ name }: { name: string }) {
  const mots = name
    .replace(/^(m\.|mme|mr|mlle|dr)\s+/gi, '')
    .replace(/\bet\s+(m\.|mme)\s+/gi, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
  const initiales =
    mots.length >= 2
      ? `${mots[0][0] ?? ''}${mots[mots.length - 1][0] ?? ''}`.toUpperCase()
      : (mots[0]?.slice(0, 2) ?? 'CL').toUpperCase()
  const hash = [...name].reduce((acc, ch) => acc + ch.charCodeAt(0), 0)
  const pal = AVATAR_PALETTES[hash % AVATAR_PALETTES.length]

  return (
    <span
      className="avatar avatar--sm"
      style={{ background: pal.bg, color: pal.fg, border: `1px solid ${pal.border}` }}
      aria-hidden
    >
      {initiales}
    </span>
  )
}

export function Card({
  title,
  subtitle,
  icon,
  action,
  flush,
  children,
  className,
}: {
  title?: ReactNode
  subtitle?: ReactNode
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
          <div className="card__title-wrap">
            {icon && <span className="card__icon-box">{icon}</span>}
            <div>
              <h3>{title}</h3>
              {subtitle && <span className="card__subtitle">{subtitle}</span>}
            </div>
          </div>
          {action}
        </header>
      )}
      <div className={flush ? 'card__body card__body--flush' : 'card__body'}>{children}</div>
    </section>
  )
}

export function Kpi({
  label,
  value,
  unit,
  foot,
  icon,
  featured,
}: {
  label: string
  value: ReactNode
  unit?: string
  foot?: ReactNode
  icon?: ReactNode
  featured?: boolean
}) {
  return (
    <div className={featured ? 'card kpi kpi--featured' : 'card kpi'}>
      <div className="kpi__top">
        <span className="kpi__label">{label}</span>
        {icon && <span className="kpi__icon">{icon}</span>}
      </div>
      <span className="kpi__value">
        {value}
        {unit && <small>{unit}</small>}
      </span>
      {foot && <span className="kpi__foot">{foot}</span>}
    </div>
  )
}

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
        {children && <div className="alert__detail">{children}</div>}
      </div>
    </div>
  )
}

/** États de chargement et d'erreur. */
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
        <Alert tone="danger" title="Chargement impossible">
          {erreur}.{' '}
          {recharger && (
            <button className="btn btn--secondary btn--sm" onClick={recharger}>
              Réessayer
            </button>
          )}
        </Alert>
      </div>
    )
  if (chargement) return <div className="empty" role="status">Chargement…</div>
  return null
}
