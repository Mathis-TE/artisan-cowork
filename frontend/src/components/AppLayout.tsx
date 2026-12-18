/** Mise en page de l'application : menu latéral, état de l'API, déconnexion, puis la page courante. */
import { NavLink, Outlet } from 'react-router-dom'
import {
  Bell,
  Calculator,
  CalendarDays,
  FileSignature,
  Handshake,
  KanbanSquare,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  ReceiptText,
  Search,
} from 'lucide-react'
import { Logo } from './Logo'
import { ApiStatus } from './ApiStatus'
import { AUJOURDHUI } from '../data/demo'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { useSession } from '../lib/session'
import { formatDateLongue } from '../lib/format'

const liens = [
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboard, end: true },
  { to: '/affaires', label: 'Affaires', icon: KanbanSquare },
  { to: '/pre-devis', label: 'Devis', icon: FileSignature },
  { to: '/factures', label: 'Factures fournisseurs', icon: ReceiptText },
  { to: '/comptabilite', label: 'Comptabilité', icon: Calculator },
  { to: '/planning', label: 'Planning des poses', icon: CalendarDays },
  { to: '/question', label: 'Question au référentiel', icon: MessageSquare },
  { to: '/partenariats', label: 'Référentiel & partenaires', icon: Handshake },
  { to: '/alertes', label: 'Alertes & brief', icon: Bell, critiques: true },
]

/** Menu latéral (avec le nombre d'alertes critiques) et zone de contenu où s'affiche la route active. */
export function AppLayout() {
  const { data: alertes } = useApi(chargerAlertes)
  const critiques = alertes?.filter((a) => a.severite === 'critique').length ?? 0
  const session = useSession()

  return (
    <div className="app">
      <aside className="sidebar">
        <NavLink to="/" className="brand" aria-label="Accueil Copilote Ateliers Michel">
          <Logo />
          <span className="brand__name">
            Ateliers Michel
            <span className="brand__sub">Copilote</span>
          </span>
        </NavLink>

        <nav className="nav" aria-label="Navigation principale">
          <span className="nav__label">Pilotage</span>
          {liens.map(({ to, label, icon: Icon, end, critiques: avecCompteur }) => {
            const count = avecCompteur ? critiques : 0
            return (
            <NavLink key={to} to={to} end={end}>
              <Icon aria-hidden />
              <span>{label}</span>
              {count ? <span className="nav__count" aria-label={`${count} alertes critiques`}>{count}</span> : null}
            </NavLink>
            )
          })}
        </nav>

        <div className="sidebar__foot">
          <span className="avatar">B</span>
          <span className="sidebar__user">
            Bruno
            <small>Codirigeant · chiffreur</small>
          </span>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <label className="search">
            <Search aria-hidden />
            <span className="sr-only">Rechercher</span>
            <input className="input" type="search" placeholder="Client, n° de devis, référence produit…" />
          </label>
          <span className="topbar__date">{formatDateLongue(AUJOURDHUI)}</span>
          <ApiStatus />
          {session.protection && (
            <button className="btn btn--ghost btn--sm" onClick={() => session.deconnecter()} title="Se déconnecter">
              <LogOut aria-hidden /> Se déconnecter
            </button>
          )}
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
