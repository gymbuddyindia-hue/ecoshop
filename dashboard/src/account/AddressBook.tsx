import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList, ApiError } from '../lib/api'
import type { Address } from '../lib/types'
// Imported here too, so the form carries its styles into Checkout.
import './account.css'

/**
 * A customer's saved delivery addresses.
 *
 * They keep as many as they need and mark one the default, which is the one
 * checkout opens on. Changing the address for a single order happens at
 * checkout and does not touch what is saved here.
 */
export function AddressBook() {
  const qc = useQueryClient()
  const [editing, setEditing] = useState<Address | null>(null)
  const [adding, setAdding] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiList<Address>('/api/orders/addresses/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['addresses'] })

  const setDefault = useMutation({
    mutationFn: (a: Address) =>
      api(`/api/orders/addresses/${a.id}/set-default/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  const remove = useMutation({
    mutationFn: (id: number) =>
      api(`/api/orders/addresses/${id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      setConfirmDelete(null)
      refresh()
    },
  })

  const addresses = data ?? []

  return (
    <section className="account-card">
      <h3>Delivery addresses</h3>
      <p className="muted small">
        The one marked default is used for new orders. You can pick a different one while placing an
        order.
      </p>

      {isLoading && <p className="muted">Loading…</p>}
      {!isLoading && addresses.length === 0 && !adding && (
        <p className="muted">No addresses saved yet. Add one so checkout is quicker.</p>
      )}

      {addresses.map((a) =>
        editing?.id === a.id ? (
          <AddressForm
            key={a.id}
            address={a}
            onCancel={() => setEditing(null)}
            onSaved={() => {
              setEditing(null)
              refresh()
            }}
          />
        ) : (
          <div key={a.id} className={`address-row${a.is_default ? ' is-default' : ''}`}>
            <div className="address-main">
              <div className="address-head">
                <strong>{a.label || 'Address'}</strong>
                {a.is_default && <span className="default-tag">Default</span>}
              </div>
              <div>
                {a.line}, {a.pincode}
              </div>
              <div className="muted small">{a.phone}</div>
            </div>
            <div className="address-actions">
              {!a.is_default && (
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => setDefault.mutate(a)}
                  disabled={setDefault.isPending}
                >
                  Make default
                </button>
              )}
              <button className="btn btn-ghost btn-sm" onClick={() => setEditing(a)}>
                Edit
              </button>
              {confirmDelete === a.id ? (
                <>
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={() => remove.mutate(a.id)}
                    disabled={remove.isPending}
                  >
                    Really delete
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => setConfirmDelete(null)}>
                    Keep
                  </button>
                </>
              ) : (
                <button className="btn btn-ghost btn-sm" onClick={() => setConfirmDelete(a.id)}>
                  Delete
                </button>
              )}
            </div>
          </div>
        ),
      )}

      {adding ? (
        <AddressForm
          onCancel={() => setAdding(false)}
          onSaved={() => {
            setAdding(false)
            refresh()
          }}
        />
      ) : (
        <button className="btn btn-ghost" onClick={() => setAdding(true)}>
          + Add an address
        </button>
      )}
    </section>
  )
}

/** Add a new address, or edit a saved one when `address` is given. */
export function AddressForm({
  address,
  onCancel,
  onSaved,
}: {
  address?: Address
  onCancel: () => void
  onSaved: (a: Address) => void
}) {
  const [label, setLabel] = useState(address?.label ?? 'Home')
  const [line, setLine] = useState(address?.line ?? '')
  const [pincode, setPincode] = useState(address?.pincode ?? '')
  const [phone, setPhone] = useState(address?.phone ?? '')

  const save = useMutation({
    mutationFn: () =>
      api<Address>(
        address ? `/api/orders/addresses/${address.id}/` : '/api/orders/addresses/',
        {
          method: address ? 'PATCH' : 'POST',
          body: { label, line, pincode, phone },
        },
      ),
    onSuccess: onSaved,
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''

  return (
    <div className="address-form">
      <label className="field">
        <span>Label (Home, Work)</span>
        <input className="input" value={label} onChange={(e) => setLabel(e.target.value)} />
      </label>
      <label className="field">
        <span>Address</span>
        <textarea
          className="input"
          rows={2}
          placeholder="House name or number, street, landmark"
          value={line}
          onChange={(e) => setLine(e.target.value)}
        />
      </label>
      <label className="field">
        <span>Pincode</span>
        <input
          className="input"
          inputMode="numeric"
          value={pincode}
          onChange={(e) => setPincode(e.target.value)}
        />
      </label>
      <label className="field">
        <span>Phone for this delivery</span>
        <input
          className="input"
          inputMode="tel"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      </label>
      {errorMsg && <p className="error-text">{errorMsg}</p>}
      <div className="form-actions">
        <button className="btn btn-ghost" onClick={onCancel}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          disabled={save.isPending || !line.trim() || !pincode.trim() || !phone.trim()}
          onClick={() => save.mutate()}
        >
          {address ? 'Save changes' : 'Save address'}
        </button>
      </div>
    </div>
  )
}
