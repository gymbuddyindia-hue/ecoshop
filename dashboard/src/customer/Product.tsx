import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useCart } from './cart'
import { availableWhole, checkQuantity, shortfallMessage } from './stock'
import type { Listing } from '../lib/types'
import './product.css'

/**
 * One product, on its own page.
 *
 * The section list is a scanning view with a thumbnail; this is where a customer
 * actually looks at the produce before buying, so the photos get the space they
 * need and everything the seller wrote is shown in full.
 */
export function Product() {
  const { id } = useParams()
  const nav = useNavigate()
  const { lines, add, setQty } = useCart()
  const [photoIndex, setPhotoIndex] = useState(0)
  const [limit, setLimit] = useState('')
  const [busy, setBusy] = useState(false)
  const [added, setAdded] = useState(false)

  const { data: listing, isLoading, error } = useQuery({
    queryKey: ['listing', id],
    queryFn: () => api<Listing>(`/api/listings/${id}/`),
  })

  const inCart = lines.find((l) => l.listing.id === Number(id))?.qty ?? 0

  async function onAdd() {
    if (!listing) return
    setBusy(true)
    const check = await checkQuantity(listing.id, inCart + 1)
    setBusy(false)
    if (check && !check.ok) {
      setQty(listing.id, availableWhole(check))
      setAdded(false)
      setLimit(shortfallMessage(listing.item_name, check))
      return
    }
    setLimit('')
    add(listing)
    setAdded(true)
    window.setTimeout(() => setAdded(false), 2000)
  }

  if (isLoading) {
    return (
      <div className="shop">
        <ProductHeader onBack={() => nav(-1)} title="Product" />
        <main className="shop-body">
          <p className="empty-state">Loading…</p>
        </main>
      </div>
    )
  }

  if (error || !listing) {
    return (
      <div className="shop">
        <ProductHeader onBack={() => nav(-1)} title="Product" />
        <main className="shop-body">
          <p className="empty-state">
            This product is not available. It may have been sold out or taken off sale.
          </p>
          <button className="btn btn-primary" onClick={() => nav('/shop')}>
            Back to the shop
          </button>
        </main>
      </div>
    )
  }

  const price = listing.approved_price ?? listing.proposed_price
  const photos = listing.photos
  const shown = photos[photoIndex]
  const onSale = listing.status === 'live'

  return (
    <div className="shop">
      <ProductHeader onBack={() => nav(-1)} title={listing.item_name} />

      <main className="shop-body product-page">
        {shown ? (
          <img className="product-photo" src={shown.image} alt={listing.item_name} />
        ) : (
          <div className="product-photo placeholder">No photo yet</div>
        )}

        {photos.length > 1 && (
          <div className="product-thumbs">
            {photos.map((p, i) => (
              <button
                key={p.id}
                className={`product-thumb${i === photoIndex ? ' is-active' : ''}`}
                onClick={() => setPhotoIndex(i)}
                aria-label={`Photo ${i + 1} of ${photos.length}`}
              >
                <img src={p.image} alt="" />
              </button>
            ))}
          </div>
        )}

        <h2 className="product-name">{listing.item_name}</h2>
        {listing.item_name_ml && <div className="ml product-name-ml">{listing.item_name_ml}</div>}
        <div className="product-price">
          ₹{price} <span className="muted">per {listing.unit_name}</span>
        </div>

        {!onSale && <p className="notice">This item is not on sale at the moment.</p>}

        {listing.description && <p className="product-desc">{listing.description}</p>}

        <dl className="product-facts">
          <div>
            <dt>Sold by</dt>
            <dd>{listing.is_department ? 'Agricultural office' : listing.seller_name}</dd>
          </div>
          <div>
            <dt>Sold in</dt>
            <dd>{listing.unit_name}</dd>
          </div>
          <div>
            <dt>Section</dt>
            <dd>{listing.section.replace(/-/g, ' ')}</dd>
          </div>
        </dl>

        {limit && <p className="notice">{limit}</p>}
        {added && <p className="notice">Added to your cart.</p>}
      </main>

      <div className="action-bar">
        {inCart > 0 && <span className="muted">{inCart} in cart</span>}
        <button className="btn btn-primary" onClick={onAdd} disabled={busy || !onSale}>
          {busy ? 'Checking…' : inCart > 0 ? 'Add another' : 'Add to cart'}
        </button>
        {inCart > 0 && (
          <button className="btn btn-ghost" onClick={() => nav('/cart')}>
            View cart
          </button>
        )}
      </div>
    </div>
  )
}

function ProductHeader({ onBack, title }: { onBack: () => void; title: string }) {
  return (
    <header className="shop-header">
      <button className="back" onClick={onBack} aria-label="Back">
        ‹
      </button>
      <div className="brand-line">
        <strong>{title}</strong>
      </div>
      <span style={{ width: 34 }} />
    </header>
  )
}
