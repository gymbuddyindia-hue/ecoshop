import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { SignOutButton } from '../components/SignOutButton'
import { SearchField, matchesSearch } from '../components/SearchField'
import { ProductCard } from './ProductCard'
import { useAddToCart } from './useAddToCart'
import type { Listing, Section } from '../lib/types'

/**
 * The front of the shop: sections to browse, and a search to skip them.
 *
 * Browsing by section is fine when you are looking around, and slow when you
 * came for one thing. Somebody after tomatoes should not have to know that
 * tomatoes live under Fruits and Vegetables. Typing shows matching produce
 * straight away, from every section at once, and searches the Malayalam name
 * and the seller's name as well as the English name.
 */
export function Shop() {
  const nav = useNavigate()
  const [search, setSearch] = useState('')
  const { onAdd, added, limit, setLimit, checking } = useAddToCart()

  const sections = useQuery({
    queryKey: ['sections'],
    queryFn: () => apiList<Section>('/api/catalogue/sections/'),
  })

  // Every live listing, fetched once and filtered here so results appear as the
  // letters are typed rather than after a round trip per keystroke. At
  // panchayat scale the whole shop is a few hundred rows.
  const listings = useQuery({
    queryKey: ['listings', 'shop-all'],
    queryFn: () => apiList<Listing>('/api/listings/?shop=1'),
  })

  const searching = search.trim().length > 0
  const all = listings.data ?? []
  const matches = useMemo(
    () =>
      all.filter((l) =>
        matchesSearch([l.item_name, l.item_name_ml, l.seller_name, l.description], search),
      ),
    [all, search],
  )

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>Eco-Shop</strong>
          <span>C/o Makkaraparamba Agricultural Office</span>
        </div>
        <SignOutButton />
      </header>

      <main className="shop-body">
        <SearchField
          value={search}
          onChange={setSearch}
          placeholder="Search for a vegetable, fruit or seller"
          label="Search the shop"
          showing={matches.length}
          total={all.length}
        />

        {searching ? (
          <>
            {listings.isLoading && <p className="empty-state">Loading…</p>}
            {matches.map((l) => (
              <ProductCard
                key={l.id}
                listing={l}
                onAdd={onAdd}
                busy={checking === l.id}
              />
            ))}
            {!listings.isLoading && matches.length === 0 && (
              <p className="empty-state">
                Nothing matches "{search.trim()}". Try a shorter word, or clear the search to
                browse.
              </p>
            )}
          </>
        ) : (
          <>
            <p className="shop-title">Fresh from local farmers</p>
            {sections.isLoading && <p className="empty-state">Loading…</p>}
            {sections.error && (
              <p className="empty-state">Could not load. Pull to refresh or try again.</p>
            )}
            {(sections.data ?? []).map((s) => (
              <button
                key={s.id}
                className="section-card"
                onClick={() => nav(`/section/${s.slug}`)}
                style={{ width: '100%', textAlign: 'left', background: 'var(--color-surface)' }}
              >
                <div>
                  <strong>{s.name_en}</strong>
                  <div className="ml">{s.name_ml}</div>
                </div>
                <span className="chev">›</span>
              </button>
            ))}
            {sections.data && sections.data.length === 0 && (
              <p className="empty-state">No sections yet. Please check back soon.</p>
            )}
          </>
        )}
      </main>

      {limit && (
        <div className="action-bar">
          <span style={{ flex: 1 }}>{limit}</span>
          <button className="btn btn-ghost btn-sm" onClick={() => setLimit('')}>
            Close
          </button>
        </div>
      )}
      {added && !limit && (
        <div className="action-bar">
          <span style={{ flex: 1 }}>{added} added to your cart.</span>
          <button className="btn btn-primary btn-sm" onClick={() => nav('/cart')}>
            View cart
          </button>
        </div>
      )}
    </div>
  )
}
