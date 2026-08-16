import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { useCart } from './cart'
import { availableWhole, checkQuantity, shortfallMessage } from './stock'
import type { Listing } from '../lib/types'

export function Section() {
  const { slug = '' } = useParams()
  const nav = useNavigate()
  const { lines, add, setQty } = useCart()
  const [added, setAdded] = useState<string>('')
  const [limit, setLimit] = useState<string>('')
  const [checking, setChecking] = useState<number | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['listings', slug],
    // shop=1 asks for "things I could buy". For a customer it changes nothing;
    // for a farmer it leaves their own produce out, so they cannot put in the
    // cart something checkout would refuse.
    queryFn: () => apiList<Listing>(`/api/listings/?shop=1&section=${encodeURIComponent(slug)}`),
  })

  async function onAdd(listing: Listing) {
    const inCart = lines.find((l) => l.listing.id === listing.id)?.qty ?? 0
    setChecking(listing.id)
    // The shop shows no stock figure, so this is where the customer finds out —
    // and only if what they now want is more than is left.
    const check = await checkQuantity(listing.id, inCart + 1)
    setChecking(null)
    if (check && !check.ok) {
      setQty(listing.id, availableWhole(check))
      setAdded('')
      setLimit(shortfallMessage(listing.item_name, check))
      return
    }
    setLimit('')
    add(listing)
    setAdded(listing.item_name)
    window.setTimeout(() => setAdded(''), 1600)
  }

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
        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load products.</p>}
        {(data ?? []).map((l) => {
          const photo = l.photos?.[0]?.image
          const price = l.approved_price ?? l.proposed_price
          return (
            <div className="product" key={l.id}>
              <button
                className="product-open"
                onClick={() => nav(`/product/${l.id}`)}
                aria-label={`Open ${l.item_name}`}
              >
                {photo ? (
                  <img className="thumb" src={photo} alt={l.item_name} />
                ) : (
                  <div className="thumb placeholder">No photo</div>
                )}
                <div className="info">
                  <h3>{l.item_name}</h3>
                  {l.item_name_ml && <div className="ml">{l.item_name_ml}</div>}
                  <div className="price">
                    ₹{price} <span className="muted">/ {l.unit_name}</span>
                  </div>
                  <div className="muted">Sold by {l.seller_name}</div>
                  {l.description && <div className="desc">{l.description}</div>}
                </div>
              </button>
              <div className="add-col">
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => onAdd(l)}
                  disabled={checking === l.id}
                >
                  Add
                </button>
              </div>
            </div>
          )
        })}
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
