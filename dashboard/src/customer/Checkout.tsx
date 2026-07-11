import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList, ApiError } from '../lib/api'
import { useCart } from './cart'
import type { Address, CustomerOrder } from '../lib/types'

const PAYMENT_MODES: { value: string; label: string }[] = [
  { value: 'cod_cash', label: 'Cash on delivery' },
  { value: 'cod_upi', label: "UPI at delivery (pay to the department's UPI)" },
]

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

  useEffect(() => {
    if (selected === null && addresses.data && addresses.data.length > 0) {
      setSelected(addresses.data[0].id)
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
        {(addresses.data ?? []).map((a) => (
          <label key={a.id} className={`radio-row${selected === a.id ? ' selected' : ''}`}>
            <input
              type="radio"
              name="addr"
              checked={selected === a.id}
              onChange={() => setSelected(a.id)}
            />
            <div>
              {a.label && <strong>{a.label} </strong>}
              <div>{a.line}, {a.pincode}</div>
              <div className="muted">{a.phone}</div>
            </div>
          </label>
        ))}

        {adding ? (
          <AddressForm
            onCancel={() => setAdding(false)}
            onSaved={(a) => {
              setSelected(a.id)
              setAdding(false)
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

function AddressForm({
  onCancel,
  onSaved,
}: {
  onCancel: () => void
  onSaved: (a: Address) => void
}) {
  const qc = useQueryClient()
  const [label, setLabel] = useState('Home')
  const [line, setLine] = useState('')
  const [pincode, setPincode] = useState('')
  const [phone, setPhone] = useState('')

  const save = useMutation({
    mutationFn: () =>
      api<Address>('/api/orders/addresses/', {
        method: 'POST',
        body: { label, line, pincode, phone },
      }),
    onSuccess: (a) => {
      qc.invalidateQueries({ queryKey: ['addresses'] })
      onSaved(a)
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''

  return (
    <div className="card" style={{ padding: '0.9rem', marginTop: '0.5rem' }}>
      <label className="field">
        <span>Label (Home, Work)</span>
        <input className="input" value={label} onChange={(e) => setLabel(e.target.value)} />
      </label>
      <label className="field">
        <span>Address</span>
        <input className="input" value={line} onChange={(e) => setLine(e.target.value)} />
      </label>
      <label className="field">
        <span>Pincode</span>
        <input className="input" inputMode="numeric" value={pincode} onChange={(e) => setPincode(e.target.value)} />
      </label>
      <label className="field">
        <span>Phone</span>
        <input className="input" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
      </label>
      {errorMsg && <p className="error-text">{errorMsg}</p>}
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <button className="btn btn-ghost" onClick={onCancel}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          disabled={save.isPending || !line || !pincode || !phone}
          onClick={() => save.mutate()}
        >
          Save address
        </button>
      </div>
    </div>
  )
}
