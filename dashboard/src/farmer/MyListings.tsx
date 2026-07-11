import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Listing } from '../lib/types'

function statusLabel(s: string): string {
  return s.replace(/_/g, ' ')
}

export function MyListings() {
  const nav = useNavigate()
  const { user, logout } = useAuth()

  const { data, isLoading, error } = useQuery({
    queryKey: ['my-listings'],
    queryFn: () => apiList<Listing>('/api/listings/'),
  })

  // The endpoint returns own + all live listings (for market context); show only
  // the farmer's own here, matching the native app.
  const mine = (data ?? []).filter((l) => l.seller === user?.id)

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>My listings</strong>
          <span>{user?.name || 'Farmer'}</span>
        </div>
        <button className="btn btn-sm btn-ghost" onClick={logout}>
          Sign out
        </button>
      </header>

      <main className="shop-body">
        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.8rem', marginBottom: '1rem' }}
          onClick={() => nav('/new-listing')}
        >
          + List new produce
        </button>

        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load your listings.</p>}
        {data && mine.length === 0 && (
          <p className="empty-state">No listings yet. Tap “List new produce” to add your first item.</p>
        )}

        {mine.map((l) => {
          const price = l.approved_price ?? l.proposed_price
          const pending = l.photos.filter((p) => !p.is_approved).length
          return (
            <button
              key={l.id}
              className="order-card"
              style={{ width: '100%', textAlign: 'left' }}
              onClick={() => nav(`/listing/${l.id}`)}
            >
              <div className="head">
                <span>{l.item_name}</span>
                <span className={`pill pill-${l.status}`}>{statusLabel(l.status)}</span>
              </div>
              <div className="muted" style={{ fontSize: 'var(--text-sm)' }}>
                {l.approved_price ? `Selling at ₹${price}` : `Proposed ₹${price}`} · Stock{' '}
                {l.stock_qty} {l.unit_name}
              </div>
              <div className="muted" style={{ fontSize: 'var(--text-sm)' }}>
                📷 {l.photos.length}/5 photos
                {pending > 0 && ` · ${pending} awaiting office check`}
              </div>
            </button>
          )
        })}
      </main>
    </div>
  )
}
