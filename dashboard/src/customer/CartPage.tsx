import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCart, priceOf } from './cart'
import { availableWhole, checkQuantity, shortfallMessage } from './stock'
import type { Listing } from '../lib/types'

export function Cart() {
  const nav = useNavigate()
  const { lines, setQty, total } = useCart()
  const [limit, setLimit] = useState('')
  const [busy, setBusy] = useState<number | null>(null)

  /** Only an increase can run past the stock, so only it needs the server. */
  async function onMore(listing: Listing, qty: number) {
    setBusy(listing.id)
    const check = await checkQuantity(listing.id, qty)
    setBusy(null)
    if (check && !check.ok) {
      setQty(listing.id, availableWhole(check))
      setLimit(shortfallMessage(listing.item_name, check))
      return
    }
    setLimit('')
    setQty(listing.id, qty)
  }

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>Your cart</strong>
          <span>{lines.length} item{lines.length === 1 ? '' : 's'}</span>
        </div>
      </header>

      <main className="shop-body">
        {lines.length === 0 ? (
          <div className="empty-state">
            <p>Your cart is empty.</p>
            <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => nav('/shop')}>
              Browse produce
            </button>
          </div>
        ) : (
          <>
            {lines.map(({ listing, qty }) => (
              <div className="cart-line" key={listing.id}>
                <div className="grow">
                  <strong>{listing.item_name}</strong>
                  {listing.item_name_ml && (
                    <div className="ml muted">{listing.item_name_ml}</div>
                  )}
                  <div className="muted">
                    ₹{listing.approved_price ?? listing.proposed_price} / {listing.unit_name}
                  </div>
                </div>
                <div className="stepper">
                  <button
                    onClick={() => {
                      setLimit('')
                      setQty(listing.id, qty - 1)
                    }}
                    aria-label="Less"
                  >
                    −
                  </button>
                  <span>{qty}</span>
                  <button
                    onClick={() => onMore(listing, qty + 1)}
                    disabled={busy === listing.id}
                    aria-label="More"
                  >
                    +
                  </button>
                </div>
                <strong style={{ minWidth: 64, textAlign: 'right' }}>
                  ₹{(priceOf(listing) * qty).toFixed(2)}
                </strong>
              </div>
            ))}

            {limit && <p className="notice" style={{ marginTop: '0.8rem' }}>{limit}</p>}

            <div className="summary-row total" style={{ marginTop: '1rem' }}>
              <span>Total</span>
              <span>₹{total.toFixed(2)}</span>
            </div>
            <button
              className="btn btn-primary"
              style={{ width: '100%', justifyContent: 'center', padding: '0.8rem', marginTop: '0.5rem' }}
              onClick={() => nav('/checkout')}
            >
              Proceed to checkout
            </button>
          </>
        )}
      </main>
    </div>
  )
}
