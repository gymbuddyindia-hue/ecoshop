import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import './layout.css'

const NAV = [
  { to: '/listings', label: 'Listings', icon: '🧺' },
  { to: '/inventory', label: 'Inventory', icon: '📦' },
  { to: '/catalogue', label: 'Catalogue', icon: '📒' },
  { to: '/farmers', label: 'Farmers', icon: '🧑‍🌾' },
  { to: '/customers', label: 'Customers', icon: '🧑‍🤝‍🧑' },
  { to: '/delivery-areas', label: 'Delivery areas', icon: '📍' },
  { to: '/reports', label: 'Reports', icon: '📊' },
]

export function Layout() {
  const { user, logout } = useAuth()

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">🌱</span>
          <div>
            <strong>EcoShop</strong>
            <span className="brand-sub">Control panel</span>
          </div>
        </div>

        <nav className="nav">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}
            >
              <span className="nav-icon" aria-hidden>
                {item.icon}
              </span>
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot muted">
          Makkaraparamba Panchayat
          <br />
          Department of Agriculture
          <br />
          <br />
          All rights reserved. Sanin Nisar Fahad.
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div />
          <div className="user-chip">
            <div className="user-meta">
              <strong>{user?.name || user?.phone}</strong>
              <span className="muted">{user?.role_display}</span>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={logout}>
              Sign out
            </button>
          </div>
        </header>

        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
