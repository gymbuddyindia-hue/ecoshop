import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList, ApiError } from '../lib/api'
import { useCart } from './cart'
import { AddressForm } from '../account/AddressBook'
import type { Address, CustomerOrder } from '../lib/types'

const PAYMENT_MODES: { value: string; label: string }[] = [
  { value: 'cod_cash', label: 'Cash on delivery' },
  { value: 'cod_upi', label: "UPI at delivery (pay to the department's UPI)" },
]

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
    queryFn: () => apiList<{ pincode: string; is_active: boolean }>('/api/orders/serviceable-areas/'),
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

  const place = useMutation({
    mutationFn: () =>
      api<CustomerOrder>('/api/orders/', {
        method: 'POST',
        body: {
          address: selected,
          payment_mode: mode,
          items: lines.map((l) => ({ listing: l.listing.id, qty: String(l.qty) })),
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
            Order #{placed.id} for ₹{placed.total} is confirmed. The farmer will prepare your items
            for delivery.
          </p>
          <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => nav('/orders')}>
            View my orders
          </button>
        </div>
      </div>
    )
  }

  const servicePincodes = (areas.data ?? []).filter((a) => a.is_active).map((a) => a.pincode)
  const saved = addresses.data ?? []
  const chosen = saved.find((a) => a.id === selected)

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
        <h3>Delivery address</h3>
        {servicePincodes.length > 0 && (
          <p className="notice">We deliver to pincodes: {servicePincodes.join(', ')}</p>
        )}
        {saved.length > 0 && (
          <>
            <label className="field">
              <span>Deliver this order to</span>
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
        {PAYMENT_MODES.map((m) => (
          <label key={m.value} className={`radio-row${mode === m.value ? ' selected' : ''}`}>
            <input type="radio" name="pay" checked={mode === m.value} onChange={() => setMode(m.value)} />
            {m.label}
          </label>
        ))}

        <div className="summary-row total" style={{ marginTop: '1.2rem' }}>
          <span>Total to pay</span>
          <span>₹{total.toFixed(2)}</span>
        </div>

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
