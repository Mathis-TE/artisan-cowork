import { NavLink, Outlet } from 'react-router-dom'
import {
  Bell,
  Calculator,
  CalendarDays,
  FileSignature,
  Handshake,
  KanbanSquare,
  LayoutDashboard,
  MessageSquare,
  Palette,
  ReceiptText,
  Search,
} from 'lucide-react'
import { Logo } from './Logo'
import { ApiStatus } from './ApiStatus'
import { AUJOURDHUI } from '../data/demo'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { formatDateLongue } from '../lib/format'

const liens = [
  { to: '/affaires', label: 'Affaires', icon: KanbanSquare },
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboard, end: true },
  { to: '/pre-devis', label: 'Devis', icon: FileSignature },
  { to: '/factures', label: 'Factures fournisseurs', icon: ReceiptText },
  { to: '/comptabilite', label: 'Comptabilité', icon: Calculator },
  { to: '/planning', label: 'Planning des poses', icon: CalendarDays },
  { to: '/question', label: 'Question au référentiel', icon: MessageSquare },
  { to: '/partenariats', label: 'Référentiel & partenaires', icon: Handshake },
  { to: '/alertes', label: 'Alertes & brief', icon: Bell, critiques: true },
]

export function AppLayout() {
  const { data: alertes } = useApi(chargerAlertes)
  const critiques = alertes?.filter((a) => a.severite === 'critique').length ?? 0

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
          <span className="nav__label">Projet</span>
          <NavLink to="/charte">
            <Palette aria-hidden />
            <span>Charte graphique</span>
          </NavLink>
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
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
