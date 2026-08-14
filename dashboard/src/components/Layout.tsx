import { NavLink, Outlet, useNavigate } from 'react-router-dom'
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
  const nav = NAV.filter((item) => !item.primaryOnly || user?.role === 'primary')

  return (
    <div className="shell">
      <aside className="sidebar">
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
            <span className="brand-sub">Makkaraparamba Agricultural Office</span>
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
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot muted">
          Makkaraparamba Agricultural Office
          <br />
          Department of Agriculture
          <br />
          <br />
          © 2026 GymBuddy India. All rights reserved.
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div />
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
