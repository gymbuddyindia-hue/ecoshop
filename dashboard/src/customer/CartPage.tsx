import { useNavigate } from 'react-router-dom'
import { useCart, priceOf } from './cart'

export function Cart() {
  const nav = useNavigate()
  const { lines, setQty, total } = useCart()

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
                  <div className="muted">
                    ₹{listing.approved_price ?? listing.proposed_price} / {listing.unit_name}
                  </div>
                </div>
                <div className="stepper">
                  <button onClick={() => setQty(listing.id, qty - 1)} aria-label="Less">
                    −
                  </button>
                  <span>{qty}</span>
                  <button onClick={() => setQty(listing.id, qty + 1)} aria-label="More">
                    +
                  </button>
                </div>
                <strong style={{ minWidth: 64, textAlign: 'right' }}>
                  ₹{(priceOf(listing) * qty).toFixed(2)}
                </strong>
              </div>
            ))}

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
