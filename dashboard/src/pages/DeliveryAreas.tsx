import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList } from '../lib/api'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'
import { Modal } from '../components/Modal'
import type { ServiceableArea } from '../lib/types'
import './table-page.css'
import { SearchField, matchesSearch } from '../components/SearchField'

/**
 * The pincodes the department delivers to, and the terms for each one.
 *
 * A village twenty minutes away does not cost the same to reach as one an hour
 * away, so every pincode carries its own minimum order and its own delivery
 * charge. Order at least the minimum and delivery is free; order less and the
 * charge is added at checkout.
 *
 * Both default to zero, which reads as free delivery with no minimum, so a
 * pincode nobody has configured behaves exactly as it always did.
 */
export function DeliveryAreas() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [pincode, setPincode] = useState('')
  const [placeName, setPlaceName] = useState('')
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<number | null>(null)
  const [sentForApproval, setSentForApproval] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['serviceable-areas'],
    queryFn: () => apiList<ServiceableArea>('/api/orders/serviceable-areas/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['serviceable-areas'] })

  const add = useMutation({
    mutationFn: () =>
      api('/api/orders/serviceable-areas/', {
        method: 'POST',
        body: { pincode: pincode.trim(), place_name: placeName.trim() },
      }),
    onSuccess: () => {
      setPincode('')
      setPlaceName('')
      setError('')
      refresh()
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not add the pincode.'),
  })

  const confirm = useConfirm()
  const toggle = useMutation({
    mutationFn: (a: ServiceableArea) =>
      api(`/api/orders/serviceable-areas/${a.id}/`, {
        method: 'PATCH',
        body: { is_active: !a.is_active },
      }),
    onSuccess: refresh,
  })

  /** Either the change happened, or it went to the Primary Controller. */
  const settle = (result: unknown) => {
    setSentForApproval(filedForApproval(result) ?? '')
    refresh()
  }

  // Removing a pincode stops everyone there ordering, so it needs the Primary
  // Controller. Pausing it does not, and stays on the Pause button above.
  const remove = useMutation({
    mutationFn: (a: ServiceableArea) =>
      api(`/api/orders/serviceable-areas/${a.id}/`, { method: 'DELETE' }),
    onSuccess: settle,
  })

  const allAreas = data ?? []
  const areas = allAreas.filter((a) => matchesSearch([a.pincode, a.place_name], search))

  function onAdd(e: FormEvent) {
    e.preventDefault()
    if (pincode.trim()) add.mutate()
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Delivery areas</h1>
          <p className="muted">
            Customers can only have an order delivered to these pincodes. Each one sets its own
            minimum order and the delivery charge that applies below it.
          </p>
        </div>
      </header>

      {sentForApproval && (
        <ApprovalNotice message={sentForApproval} onDismiss={() => setSentForApproval('')} />
      )}

      <form
        className="card"
        style={{ padding: '1rem', marginBottom: '1.25rem', display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'flex-end' }}
        onSubmit={onAdd}
      >
        <label className="field" style={{ flex: '0 0 140px' }}>
          <span>Pincode</span>
          <input className="input" value={pincode} onChange={(e) => setPincode(e.target.value)} placeholder="676301" />
        </label>
        <label className="field" style={{ flex: 1, minWidth: 180 }}>
          <span>Place name (optional)</span>
          <input className="input" value={placeName} onChange={(e) => setPlaceName(e.target.value)} placeholder="Makkaraparamba" />
        </label>
        <button className="btn btn-primary" disabled={add.isPending || !pincode.trim()}>
          Add pincode
        </button>
        <p className="muted small" style={{ flexBasis: '100%', margin: 0 }}>
          A new pincode starts with free delivery and no minimum. Use Delivery terms to set them.
        </p>
        {error && <div className="login-error" style={{ flexBasis: '100%' }}>{error}</div>}
      </form>

      <SearchField
        value={search}
        onChange={setSearch}
        placeholder="Search by pincode or place"
        label="Search delivery areas"
        showing={areas.length}
        total={allAreas.length}
      />

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Pincode</th>
              <th>Place</th>
              <th>Minimum order</th>
              <th>Delivery charge below it</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {areas.map((a) => (
              <tr key={a.id}>
                <td data-label="Pincode"><strong>{a.pincode}</strong></td>
                <td data-label="Place">{a.place_name || <span className="muted">-</span>}</td>
                <td data-label="Minimum order">
                  {Number(a.minimum_order_value) > 0 ? (
                    `₹${a.minimum_order_value}`
                  ) : (
                    <span className="muted">No minimum</span>
                  )}
                </td>
                <td data-label="Delivery charge below it">
                  {Number(a.delivery_charge) > 0 ? (
                    `₹${a.delivery_charge}`
                  ) : (
                    <span className="muted">Free</span>
                  )}
                </td>
                <td data-label="Status">
                  <span className={`pill ${a.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {a.is_active ? 'Delivering' : 'Paused'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setEditing(a.id)}>
                    Delivery terms
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      a.is_active
                        ? confirm({
                            title: `Stop delivering to ${a.pincode}?`,
                            body: <p>Customers with an address in this pincode will not be able to check out for delivery.</p>,
                            confirmLabel: 'Stop deliveries',
                            tone: 'danger',
                            onConfirm: () => toggle.mutate(a),
                          })
                        : toggle.mutate(a)
                    }
                    disabled={toggle.isPending}
                  >
                    {a.is_active ? 'Pause' : 'Resume'}
                  </button>
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={() =>
                      confirm({
                        title: `Remove pincode ${a.pincode}?`,
                        body: (
                          <>
                            <p>
                              It disappears from the delivery list along with its charges and its
                              recorded location. If you only want to pause deliveries, stop them
                              instead of removing.
                            </p>
                            <p>
                              Only the Primary Controller can remove a pincode. If you are not
                              them, this is sent to them and nothing changes until they allow it.
                            </p>
                          </>
                        ),
                        confirmLabel: 'Remove pincode',
                        tone: 'danger',
                        onConfirm: () => remove.mutate(a),
                      })
                    }
                  >
                    Remove
                  </button>
                </td>
              </tr>
            ))}
            {!isLoading && areas.length === 0 && (
              <tr><td colSpan={6} className="empty">No delivery areas yet. Add the first pincode above.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {editing !== null && (
        <DeliveryTermsModal
          area={areas.find((a) => a.id === editing)!}
          onClose={() => setEditing(null)}
          onDone={settle}
        />
      )}
    </div>
  )
}

function DeliveryTermsModal({
  area,
  onClose,
  onDone,
}: {
  area: ServiceableArea
  onClose: () => void
  onDone: (result: unknown) => void
}) {
  const [minimum, setMinimum] = useState(String(area.minimum_order_value ?? '0'))
  const [charge, setCharge] = useState(String(area.delivery_charge ?? '0'))
  const [lat, setLat] = useState(area.latitude ?? '')
  const [lng, setLng] = useState(area.longitude ?? '')

  const save = useMutation({
    mutationFn: () =>
      api(`/api/orders/serviceable-areas/${area.id}/`, {
        method: 'PATCH',
        body: {
          minimum_order_value: minimum || '0',
          delivery_charge: charge || '0',
          // Blank clears the coordinates, which switches this pincode back to
          // the flat terms above instead of distance pricing.
          latitude: lat.trim() === '' ? null : lat.trim(),
          longitude: lng.trim() === '' ? null : lng.trim(),
        },
      }),
    onSuccess: (result) => {
      onDone(result)
      onClose()
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''

  const min = Number(minimum) || 0
  const fee = Number(charge) || 0

  return (
    <Modal title={`Delivery terms for ${area.pincode}`} onClose={onClose}>
      <p className="muted">
        {area.place_name ? `${area.place_name}. ` : ''}
        These apply only to orders delivered to this pincode. A customer collecting their own order
        is never charged.
      </p>

      <label className="field">
        <span>Minimum order for free delivery (₹)</span>
        <input
          className="input"
          type="number"
          min="0"
          step="1"
          value={minimum}
          onChange={(e) => setMinimum(e.target.value)}
        />
      </label>

      <label className="field">
        <span>Delivery charge below that (₹)</span>
        <input
          className="input"
          type="number"
          min="0"
          step="1"
          value={charge}
          onChange={(e) => setCharge(e.target.value)}
        />
      </label>

      <p className="notice">
        {min <= 0
          ? 'With no minimum, delivery to this pincode is always free.'
          : fee <= 0
            ? `Orders under ₹${min} are still delivered free, because the charge is zero.`
            : `An order of ₹${min} or more is delivered free. Below that, ₹${fee} is added.`}
      </p>

      <h3 className="modal-subhead">Where this pincode is</h3>
      <p className="muted">
        Needed only to price farmers' produce by distance. Open Google Maps, right click the place,
        and click the numbers at the top of the menu to copy them. Leave both blank and this pincode
        keeps the flat terms above for every seller.
      </p>

      <div className="field-row">
        <label className="field">
          <span>Latitude</span>
          <input
            className="input"
            inputMode="decimal"
            placeholder="11.0721"
            value={lat}
            onChange={(e) => setLat(e.target.value)}
          />
        </label>
        <label className="field">
          <span>Longitude</span>
          <input
            className="input"
            inputMode="decimal"
            placeholder="76.0854"
            value={lng}
            onChange={(e) => setLng(e.target.value)}
          />
        </label>
      </div>

      <p className="notice">
        {lat.trim() && lng.trim()
          ? 'Located. Produce from a farmer whose own pincode is also located will be charged by the distance between them.'
          : 'Not located yet. Deliveries here are charged the flat terms above, whoever is selling.'}
      </p>

      <p className="muted">
        Only the Primary Controller can change what delivery costs. If you are not them, this is
        sent to them and the charges stay as they are until they allow it.
      </p>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button className="btn btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save terms'}
        </button>
      </div>
    </Modal>
  )
}
