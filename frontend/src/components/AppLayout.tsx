import { Link, NavLink, Outlet } from 'react-router-dom'
import {
  Bell,
  Calculator,
  CalendarDays,
  FileSignature,
  Handshake,
  LayoutDashboard,
  MessageSquare,
  Mic,
  Palette,
  Plus,
  Search,
  Sparkles,
} from 'lucide-react'
import { Logo } from './Logo'
import { AUJOURDHUI } from '../data/demo'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { formatDateLongue } from '../lib/format'

const liens = [
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboard, end: true },
  { to: '/pre-devis', label: 'Pré-devis', icon: FileSignature },
  { to: '/question', label: 'Question au référentiel', icon: MessageSquare },
  { to: '/partenariats', label: 'Référentiel & partenaires', icon: Handshake },
  { to: '/comptabilite', label: 'Comptabilité', icon: Calculator },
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
            <span className="brand__sub">
              <Sparkles style={{ width: 11, height: 11 }} aria-hidden /> Copilote CRM
            </span>
          </span>
        </NavLink>

        <div className="sidebar__cta">
          <Link to="/pre-devis/nouveau" className="btn btn--primary">
            <Plus aria-hidden /> Nouveau pré-devis
          </Link>
        </div>

        <nav className="nav" aria-label="Navigation principale">
          <span className="nav__label">Espace métier</span>
          {liens.map(({ to, label, icon: Icon, end, critiques: avecCompteur }) => {
            const count = avecCompteur ? critiques : 0
            return (
              <NavLink key={to} to={to} end={end}>
                <Icon aria-hidden />
                <span>{label}</span>
                {count ? (
                  <span className="nav__count" aria-label={`${count} alertes critiques`}>
                    {count}
                  </span>
                ) : null}
              </NavLink>
            )
          })}
          <span className="nav__label">Identité</span>
          <NavLink to="/charte">
            <Palette aria-hidden />
            <span>Charte graphique</span>
          </NavLink>
        </nav>

        <div className="sidebar__foot">
          <span className="avatar">BL</span>
          <span className="sidebar__user">
            Bruno Lemétayer
            <small>
              <i className="status-online" aria-hidden /> Codirigeant · chiffreur
            </small>
          </span>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <label className="search" htmlFor="global-search">
            <Search aria-hidden />
            <span className="sr-only">Rechercher</span>
            <input
              id="global-search"
              name="q"
              className="input"
              type="search"
              placeholder="Rechercher un client, un devis, un produit…"
            />
            <span className="search__kbd" aria-hidden>⌘K</span>
          </label>

          <div className="topbar__actions">
            <Link to="/pre-devis/vocal" className="topbar__pill">
              <Mic aria-hidden /> Mémo vocal
            </Link>
            <span className="topbar__pill">
              <CalendarDays aria-hidden /> {formatDateLongue(AUJOURDHUI)}
            </span>
            <Link to="/alertes" className="topbar__bell" aria-label="Voir les alertes">
              <Bell aria-hidden />
              {critiques > 0 && <span className="topbar__bell-dot" aria-hidden />}
            </Link>
          </div>
        </header>

        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
