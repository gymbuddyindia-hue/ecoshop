import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { SearchField, matchesSearch } from '../components/SearchField'
import { ProductCard } from './ProductCard'
import { useAddToCart } from './useAddToCart'
import type { Listing } from '../lib/types'

export function Section() {
  const { slug = '' } = useParams()
  const nav = useNavigate()
  const [search, setSearch] = useState('')
  const { onAdd, added, limit, setLimit, checking } = useAddToCart()

  const { data, isLoading, error } = useQuery({
    queryKey: ['listings', slug],
    // shop=1 asks for "things I could buy". For a customer it changes nothing;
    // for a farmer it leaves their own produce out, so they cannot put in the
    // cart something checkout would refuse.
    queryFn: () => apiList<Listing>(`/api/listings/?shop=1&section=${encodeURIComponent(slug)}`),
  })

  const shown = useMemo(
    () =>
      (data ?? []).filter((l) =>
        matchesSearch([l.item_name, l.item_name_ml, l.seller_name, l.description], search),
      ),
    [data, search],
  )

  return (
    <div className="shop">
      <header className="shop-header">
        <button className="back" onClick={() => nav('/shop')} aria-label="Back">
          ‹
        </button>
        <div className="brand-line">
          <strong>Products</strong>
          <span>{slug.replace(/-/g, ' ')}</span>
        </div>
        <span style={{ width: 34 }} />
      </header>

      <main className="shop-body">
        <SearchField
          value={search}
          onChange={setSearch}
          placeholder="Search in this section"
          label="Search this section"
          showing={shown.length}
          total={(data ?? []).length}
        />
        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load products.</p>}
        {shown.map((l) => (
          <ProductCard key={l.id} listing={l} onAdd={onAdd} busy={checking === l.id} />
        ))}
        {data && data.length > 0 && shown.length === 0 && (
          <p className="empty-state">Nothing in this section matches "{search.trim()}".</p>
        )}
        {data && data.length === 0 && (
          <p className="empty-state">Nothing here yet. Please check back soon.</p>
        )}
      </main>

      {limit && (
        <div className="action-bar">
          <span style={{ flex: 1 }}>{limit}</span>
          <button
            className="btn btn-ghost btn-sm"
            style={{ flex: '0 0 auto' }}
            onClick={() => setLimit('')}
          >
            OK
          </button>
        </div>
      )}

      {!limit && added && (
        <div className="action-bar" style={{ justifyContent: 'center' }}>
          <span>Added {added} to cart</span>
          <button className="btn btn-primary" onClick={() => nav('/cart')}>
            View cart
          </button>
        </div>
      )}
    </div>
  )
}
