import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList, ApiError } from '../lib/api'
import { useCart } from './cart'
import { AddressForm } from '../account/AddressBook'
import {
  DELIVERY_METHOD_LABELS,
  type Address,
  type CustomerOrder,
  type FulfilmentMethod,
  type Quote,
  type ServiceableArea,
} from '../lib/types'

function paymentModes(isDelivery: boolean): { value: string; label: string }[] {
  return isDelivery
    ? [
        { value: 'cod_cash', label: 'Cash on delivery' },
        { value: 'cod_upi', label: "UPI at delivery (pay to the department's UPI)" },
      ]
    : [
        { value: 'cod_cash', label: 'Cash when you collect it' },
        { value: 'cod_upi', label: "UPI when you collect it (pay to the department's UPI)" },
      ]
}

/** One line per address in the dropdown: enough to tell them apart at a glance. */
function addressOption(a: Address): string {
  const name = a.label || 'Address'
  const where = `${a.line}, ${a.pincode}`
  return a.is_default ? `${name} (default): ${where}` : `${name}: ${where}`
}

export function Checkout() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const { lines, total, clear } = useCart()

  const [selected, setSelected] = useState<number | null>(null)
  const [mode, setMode] = useState('cod_cash')
  const [adding, setAdding] = useState(false)
  const [placed, setPlaced] = useState<CustomerOrder | null>(null)
  const [error, setError] = useState('')

  const addresses = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiList<Address>('/api/orders/addresses/'),
  })
  const areas = useQuery({
    queryKey: ['serviceable-areas'],
    queryFn: () => apiList<ServiceableArea>('/api/orders/serviceable-areas/'),
  })

  // Open on the customer's default address. The list comes back default first,
  // so the head of it is the right answer even for older accounts that predate
  // the flag. Choosing another here changes this order only, not the default.
  useEffect(() => {
    if (selected === null && addresses.data && addresses.data.length > 0) {
      const preferred = addresses.data.find((a) => a.is_default) ?? addresses.data[0]
      setSelected(preferred.id)
    }
  }, [addresses.data, selected])

  // Each item carries its own way of being handed over now, chosen in the cart.
  // The order still records one overall method for the office's records, so it
  // is derived rather than asked again: anything being delivered makes the
  // order a delivery.
  const anyDelivered = lines.some((l) => l.method === 'home_delivery')
  const method: FulfilmentMethod = anyDelivered ? 'delivery' : 'pickup'

  // What this cart really costs, delivery included, answered by the server.
  //
  // Produce sold by a farmer is priced by how far that farmer is from this
  // address, and only the server knows where each one collects from. The
  // browser used to leave that charge out and still call the result "total to
  // pay": the customer read one number and the deliverer asked for another,
  // which on a cash delivery is how a trip gets wasted and a farmer goes home
  // unpaid. Re-asked whenever the address, the method or the cart changes.
  const quote = useQuery({
    queryKey: [
      'quote',
      selected,
      method,
      lines.map((l) => `${l.listing.id}:${l.qty}:${l.method}`).join(','),
    ],
    queryFn: () =>
      api<Quote>('/api/orders/quote/', {
        method: 'POST',
        body: {
          address: selected,
          fulfilment_method: method,
          items: lines.map((l) => ({
            listing: l.listing.id,
            qty: String(l.qty),
            method: l.method,
          })),
        },
      }),
    enabled: selected !== null && lines.length > 0,
  })

  const place = useMutation({
    mutationFn: () =>
      api<CustomerOrder>('/api/orders/', {
        method: 'POST',
        body: {
          address: selected,
          payment_mode: mode,
          fulfilment_method: method,
          items: lines.map((l) => ({
            listing: l.listing.id,
            qty: String(l.qty),
            method: l.method,
          })),
        },
      }),
    onSuccess: (order) => {
      clear()
      qc.invalidateQueries({ queryKey: ['orders'] })
      setPlaced(order)
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not place the order.'),
  })

  if (placed) {
    return (
      <div className="shop">
        <div className="confirm">
          <div className="tick">✅</div>
          <h2>Order placed</h2>
          <p className="muted">
            Order #{placed.id} for ₹{placed.total} is confirmed.{' '}
            {placed.fulfilment_method === 'pickup'
              ? 'The office will let you know when it is ready to collect.'
              : 'The farmer will prepare your items for delivery.'}
          </p>
          <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => nav('/orders')}>
            View my orders
          </button>
        </div>
      </div>
    )
  }

  const activeAreas = (areas.data ?? []).filter((a) => a.is_active)
  const servicePincodes = activeAreas.map((a) => a.pincode)
  const saved = addresses.data ?? []
  const chosen = saved.find((a) => a.id === selected)

  const isDelivery = method === 'delivery'
  const area = chosen ? activeAreas.find((a) => a.pincode === chosen.pincode) : undefined
  const minimum = Number(area?.minimum_order_value ?? 0)
  const belowMinimum = isDelivery && minimum > 0 && total < minimum
  const shortBy = Math.max(0, minimum - total)

  const deliveryCharge = quote.data ? Number(quote.data.delivery_charge) : null
  const payable = quote.data ? Number(quote.data.total) : total

  return (
    <div className="shop">
      <header className="shop-header">
        <button className="back" onClick={() => nav('/cart')} aria-label="Back">
          ‹
        </button>
        <div className="brand-line">
          <strong>Checkout</strong>
        </div>
        <span style={{ width: 34 }} />
      </header>

      <main className="shop-body">
        <h3>How you will receive these</h3>
        {/* Chosen per item back in the cart, because a farmer who cannot travel
            and the office delivering its own stock can be in one basket. Shown
            again here so nothing at the door is a surprise. */}
        <div className="receive-summary">
          {lines.map((l) => (
            <div className="receive-line" key={l.listing.id}>
              <span>
                {l.qty} {l.listing.unit_name} {l.listing.item_name}
              </span>
              <strong>{DELIVERY_METHOD_LABELS[l.method]}</strong>
            </div>
          ))}
          <button className="btn btn-ghost btn-sm" onClick={() => nav('/cart')}>
            Change in the cart
          </button>
        </div>

        <h3 style={{ marginTop: '1.4rem' }}>
          {isDelivery ? 'Delivery address' : 'Your contact details'}
        </h3>
        {!isDelivery && (
          <p className="notice">
            We still need an address on the order so the office knows who to contact.
          </p>
        )}
        {isDelivery && servicePincodes.length > 0 && (
          <p className="notice">We deliver to pincodes: {servicePincodes.join(', ')}</p>
        )}
        {saved.length > 0 && (
          <>
            <label className="field">
              <span>{isDelivery ? 'Deliver this order to' : 'Contact address for this order'}</span>
              <select
                className="input"
                value={selected ?? ''}
                onChange={(e) => setSelected(Number(e.target.value))}
              >
                {saved.map((a) => (
                  <option key={a.id} value={a.id}>
                    {addressOption(a)}
                  </option>
                ))}
              </select>
            </label>
            {chosen && (
              <div className="chosen-address">
                <div>
                  {chosen.line}, {chosen.pincode}
                </div>
                <div className="muted">{chosen.phone}</div>
              </div>
            )}
          </>
        )}

        {adding ? (
          <AddressForm
            onCancel={() => setAdding(false)}
            onSaved={(a) => {
              // Use it for this order right away; it is saved to the account too.
              setSelected(a.id)
              setAdding(false)
              qc.invalidateQueries({ queryKey: ['addresses'] })
            }}
          />
        ) : (
          <button className="btn btn-ghost" onClick={() => setAdding(true)} style={{ marginTop: '0.4rem' }}>
            + Add a new address
          </button>
        )}

        <h3 style={{ marginTop: '1.4rem' }}>Payment</h3>
        {paymentModes(isDelivery).map((m) => (
          <label key={m.value} className={`radio-row${mode === m.value ? ' selected' : ''}`}>
            <input type="radio" name="pay" checked={mode === m.value} onChange={() => setMode(m.value)} />
            {m.label}
          </label>
        ))}

        {belowMinimum && (
          <p className="notice" style={{ marginTop: '1.2rem' }}>
            The department's own stock is delivered free to this pincode on orders of ₹{minimum} or
            more. Add ₹{shortBy.toFixed(2)} more to reach it.
          </p>
        )}

        {isDelivery && quote.data && Number(quote.data.delivery_charge) > 0 && (
          <p className="notice" style={{ marginTop: '0.8rem' }}>
            The delivery charge below is the real amount. Each seller delivers their own part and
            is charged for their own journey, so it is already counted in your total.
          </p>
        )}

        <div className="summary-row" style={{ marginTop: '1.2rem' }}>
          <span>Items</span>
          <span>₹{total.toFixed(2)}</span>
        </div>
        {isDelivery && (
          <div className="summary-row">
            <span>Delivery</span>
            <span>
              {quote.isPending
                ? 'Working it out…'
                : deliveryCharge === null
                  ? 'Shown on your order'
                  : deliveryCharge > 0
                    ? `₹${deliveryCharge.toFixed(2)}`
                    : 'Free'}
            </span>
          </div>
        )}
        <div className="summary-row total">
          <span>Total to pay</span>
          <span>{quote.isPending ? '…' : `₹${payable.toFixed(2)}`}</span>
        </div>
        {isDelivery && quote.data && quote.data.sellers.length > 1 && (
          <p className="muted small">
            {quote.data.sellers.length} sellers, so {quote.data.sellers.length} trips. Each one is
            charged for their own journey.
          </p>
        )}
        {quote.isError && (
          <p className="error-text">
            Could not work out the delivery charge just now. The amount above may not include it.
            Please try again in a moment.
          </p>
        )}

        {error && <p className="error-text">{error}</p>}

        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.85rem', marginTop: '0.4rem' }}
          disabled={place.isPending || selected === null || lines.length === 0}
          onClick={() => {
            setError('')
            place.mutate()
          }}
        >
          {place.isPending ? 'Placing…' : 'Place order'}
        </button>
      </main>
    </div>
  )
}
