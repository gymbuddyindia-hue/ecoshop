import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import { SignOutButton } from '../components/SignOutButton'
import { SearchField, matchesSearch } from '../components/SearchField'
import type { Listing } from '../lib/types'

function statusLabel(s: string): string {
  return s.replace(/_/g, ' ')
}

/**
 * Listings a farmer has finished with: refused by the office, or taken off sale.
 *
 * They are kept, because a farmer should be able to see what happened and why,
 * but they are not today's work. A farmer with four old rejections was reading
 * past all of them to find the one thing actually on sale.
 */
const CLOSED_STATUSES = new Set(['rejected', 'pulled'])

type Tab = 'active' | 'closed'

export function MyListings() {
  const nav = useNavigate()
  const { user } = useAuth()
  const [tab, setTab] = useState<Tab>('active')
  const [search, setSearch] = useState('')

  const { data, isLoading, error } = useQuery({
    queryKey: ['my-listings'],
    queryFn: () => apiList<Listing>('/api/listings/'),
  })

  // The endpoint returns own + all live listings (for market context); show only
  // the farmer's own here, matching the native app.
  const mine = useMemo(
    () => (data ?? []).filter((l) => l.seller === user?.id),
    [data, user?.id],
  )

  const active = mine.filter((l) => !CLOSED_STATUSES.has(l.status))
  const closed = mine.filter((l) => CLOSED_STATUSES.has(l.status))
  const inTab = tab === 'active' ? active : closed

  const shown = useMemo(
    () =>
      inTab.filter((l) =>
        matchesSearch([l.item_name, l.item_name_ml, l.description, l.status], search),
      ),
    [inTab, search],
  )

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>My listings</strong>
          <span>{user?.name || 'Farmer'}</span>
        </div>
        <SignOutButton />
      </header>

      <main className="shop-body">
        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.8rem', marginBottom: '1rem' }}
          onClick={() => nav('/new-listing')}
        >
          + List new produce
        </button>

        {/* Two tabs rather than one long list. Refused and withdrawn produce is
            worth keeping and worth reading once, but it should not stand
            between a farmer and the thing they are actually selling today. */}
        <div className="seg">
          <button
            className={`seg-btn${tab === 'active' ? ' is-active' : ''}`}
            onClick={() => setTab('active')}
          >
            On sale and waiting
            {active.length > 0 && <span className="seg-count">{active.length}</span>}
          </button>
          <button
            className={`seg-btn${tab === 'closed' ? ' is-active' : ''}`}
            onClick={() => setTab('closed')}
          >
            Refused and withdrawn
            {closed.length > 0 && <span className="seg-count">{closed.length}</span>}
          </button>
        </div>

        {mine.length > 4 && (
          <SearchField
            value={search}
            onChange={setSearch}
            placeholder="Search your produce"
            label="Search your listings"
            showing={shown.length}
            total={inTab.length}
          />
        )}

        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load your listings.</p>}

        {data && mine.length === 0 && (
          <p className="empty-state">
            No listings yet. Tap “List new produce” to add your first item.
          </p>
        )}
        {data && mine.length > 0 && inTab.length === 0 && (
          <p className="empty-state">
            {tab === 'active'
              ? 'Nothing on sale at the moment. Tap “List new produce” to add something.'
              : 'Nothing has been refused or withdrawn. '}
          </p>
        )}
        {inTab.length > 0 && shown.length === 0 && (
          <p className="empty-state">Nothing here matches “{search.trim()}”.</p>
        )}

        {shown.map((l) => {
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
