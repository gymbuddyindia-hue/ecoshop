import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { NewOrderFlash, NotificationBell } from './NotificationBell'
import { SignOutButton } from './SignOutButton'
import './layout.css'

interface NavItem {
  to: string
  label: string
  icon: string
  primaryOnly?: boolean
}

const NAV: NavItem[] = [
  { to: '/orders', label: 'Orders', icon: '🧾' },
  { to: '/approvals', label: 'Approvals', icon: '🛡️' },
  { to: '/listings', label: 'Listings', icon: '🧺' },
  { to: '/photo-checks', label: 'Photo checks', icon: '📷' },
  { to: '/inventory', label: 'Inventory', icon: '📦' },
  { to: '/catalogue', label: 'Catalogue', icon: '📒' },
  { to: '/farmers', label: 'Farmers', icon: '🧑‍🌾' },
  { to: '/controllers', label: 'Controllers', icon: '🛡️', primaryOnly: true },
  { to: '/customers', label: 'Customers', icon: '🧑‍🤝‍🧑' },
  { to: '/delivery-areas', label: 'Delivery areas', icon: '📍' },
  { to: '/distance-charges', label: 'Distance charges', icon: '📏' },
  { to: '/reports', label: 'Reports', icon: '📊' },
]

export function Layout() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const nav = NAV.filter((item) => !item.primaryOnly || user?.role === 'primary')

  /**
   * The menu, on a phone.
   *
   * Controllers are away from the desk about half the time, so the sidebar
   * becomes a drawer over the content rather than a column beside it. On a
   * desktop this state is simply never used: the sidebar is always visible and
   * the button that sets it is hidden.
   */
  const [navOpen, setNavOpen] = useState(false)

  // Going somewhere closes the menu. Otherwise it would still be covering the
  // page they just asked for.
  useEffect(() => setNavOpen(false), [location.pathname])

  // Escape closes it, the same way it closes every dialog in the dashboard.
  useEffect(() => {
    if (!navOpen) return
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setNavOpen(false)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [navOpen])

  // How many changes are waiting on the Primary Controller. Badged in the
  // sidebar because a request nobody looks at is a delivery nobody corrects,
  // and the person who asked cannot chase it themselves.
  const { data: approvals } = useQuery({
    queryKey: ['approvals', 'pending-count'],
    queryFn: () => api<{ pending: number }>('/api/approvals/pending-count/'),
    refetchInterval: 60_000,
  })
  const waiting = approvals?.pending ?? 0

  return (
    <div className="shell">
      {navOpen && (
        <button
          className="nav-backdrop"
          onClick={() => setNavOpen(false)}
          aria-label="Close the menu"
        />
      )}

      <aside
        id="main-nav"
        className={`sidebar${navOpen ? ' is-open' : ''}`}
        aria-hidden={undefined}
      >
        <div className="brand">
          <img
            className="brand-mark"
            src={`${import.meta.env.BASE_URL}logo.png`}
            alt="Makkaraparamba Eco Shop"
            width={40}
            height={40}
          />
          <div>
            <strong>Eco-Shop</strong>
            <span className="brand-sub">C/o Makkaraparamba Agricultural Office</span>
          </div>
        </div>

        <nav className="nav">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}
            >
              <span className="nav-icon" aria-hidden>
                {item.icon}
              </span>
              {item.label}
              {item.to === '/approvals' && waiting > 0 && (
                <span className="nav-badge" aria-label={`${waiting} waiting`}>
                  {waiting}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot muted">
          C/o Makkaraparamba Agricultural Office
          <br />
          <br />
          © 2026 GymBuddy India. All rights reserved.
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <button
            className="nav-toggle"
            onClick={() => setNavOpen((open) => !open)}
            aria-label={navOpen ? 'Close the menu' : 'Open the menu'}
            aria-expanded={navOpen}
            aria-controls="main-nav"
          >
            <span aria-hidden>{navOpen ? '✕' : '☰'}</span>
            {/* Repeated from the sidebar, which is hidden behind the drawer on
                a phone. Without it nothing tells a controller that something
                is waiting for them. */}
            {!navOpen && waiting > 0 && (
              <span className="nav-toggle-dot" aria-hidden>
                {waiting}
              </span>
            )}
          </button>
          <div className="user-chip">
            <NotificationBell
              orderHref="/orders"
              onOpenOrder={navigate}
              showPreference
            />
            <div className="user-meta">
              <strong>{user?.name || user?.phone}</strong>
              <span className="muted">{user?.role_display}</span>
            </div>
            <SignOutButton className="btn btn-ghost btn-sm" />
          </div>
        </header>
        <NewOrderFlash />

        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
