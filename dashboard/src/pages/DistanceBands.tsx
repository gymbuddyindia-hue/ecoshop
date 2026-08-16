import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError } from '../lib/api'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'
import type { DeliveryDistanceBand } from '../lib/types'

/**
 * Delivery prices by distance, for produce sold by farmers.
 *
 * The department's own stock is priced per pincode (Delivery areas), because
 * the office does not move. Farmers do, so their produce is charged by how far
 * it actually has to travel.
 *
 * Bands run from one distance up to (but not including) the next, so touching
 * rows leave no gap and no overlap. The page checks that out loud rather than
 * trusting whoever typed it: a gap means an order that falls into it is not
 * charged at all, which nobody notices until a farmer queries their payout.
 */
function describeGaps(bands: DeliveryDistanceBand[]): string | null {
  const active = bands
    .filter((b) => b.is_active)
    .slice()
    .sort((a, b) => Number(a.from_km) - Number(b.from_km))

  if (active.length === 0) return 'No distance bands are set, so farmers’ produce is charged the flat pincode terms instead.'
  if (Number(active[0].from_km) > 0) return `Nothing covers 0 to ${active[0].from_km} km.`

  for (let i = 0; i < active.length - 1; i++) {
    const upper = active[i].to_km
    if (upper === null) return 'A band that runs "and above" is not the last one, so the bands after it can never apply.'
    const nextLower = active[i + 1].from_km
    if (Number(upper) < Number(nextLower)) return `Nothing covers ${upper} to ${nextLower} km.`
    if (Number(upper) > Number(nextLower)) return `${nextLower} to ${upper} km is covered twice.`
  }
  if (active[active.length - 1].to_km !== null) {
    return `Nothing covers beyond ${active[active.length - 1].to_km} km. Leave the last band's "up to" empty so it catches any distance.`
  }
  return null
}

export function DistanceBands() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['distance-bands'],
    queryFn: () => api<{ results: DeliveryDistanceBand[] }>('/api/orders/distance-bands/'),
  })
  const bands = data?.results ?? []

  const [fromKm, setFromKm] = useState('')
  const [toKm, setToKm] = useState('')
  const [minimum, setMinimum] = useState('')
  const [charge, setCharge] = useState('')

  const [sentForApproval, setSentForApproval] = useState('')

  const refresh = () => qc.invalidateQueries({ queryKey: ['distance-bands'] })

  /** Either the change happened, or it went to the Primary Controller.
   *  Every change on this page is a change to what a customer pays, so all
   *  three mutations below go through here. */
  const settle = (result: unknown) => {
    setSentForApproval(filedForApproval(result) ?? '')
    refresh()
  }

  const add = useMutation({
    mutationFn: () =>
      api('/api/orders/distance-bands/', {
        method: 'POST',
        body: {
          from_km: fromKm || '0',
          to_km: toKm.trim() === '' ? null : toKm,
          minimum_order_value: minimum || '0',
          delivery_charge: charge || '0',
        },
      }),
    onSuccess: (result) => {
      setFromKm('')
      setToKm('')
      setMinimum('')
      setCharge('')
      settle(result)
    },
  })

  const confirm = useConfirm()
  const remove = useMutation({
    mutationFn: (b: DeliveryDistanceBand) =>
      api(`/api/orders/distance-bands/${b.id}/`, { method: 'DELETE' }),
    onSuccess: settle,
  })

  const toggle = useMutation({
    mutationFn: (b: DeliveryDistanceBand) =>
      api(`/api/orders/distance-bands/${b.id}/`, {
        method: 'PATCH',
        body: { is_active: !b.is_active },
      }),
    onSuccess: settle,
  })

  const error = add.error instanceof ApiError ? add.error.message : ''
  const warning = describeGaps(bands)

  function onAdd(e: FormEvent) {
    e.preventDefault()
    add.mutate()
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Distance charges</h1>
          <p className="muted">
            What delivery costs on produce sold by a farmer, based on how far they are from the
            customer. The department's own stock is not charged this way: it uses the terms set
            against each pincode on the Delivery areas page.
          </p>
          <p className="muted">
            Only the Primary Controller can change these. Anything another controller adds,
            changes, turns off or removes here is sent to them first.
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
        <label className="field" style={{ flex: '0 0 110px' }}>
          <span>From (km)</span>
          <input className="input" type="number" min="0" step="0.5" value={fromKm} onChange={(e) => setFromKm(e.target.value)} placeholder="0" />
        </label>
        <label className="field" style={{ flex: '0 0 130px' }}>
          <span>Up to (km)</span>
          <input className="input" type="number" min="0" step="0.5" value={toKm} onChange={(e) => setToKm(e.target.value)} placeholder="leave empty" />
        </label>
        <label className="field" style={{ flex: '0 0 150px' }}>
          <span>Minimum order (₹)</span>
          <input className="input" type="number" min="0" step="1" value={minimum} onChange={(e) => setMinimum(e.target.value)} placeholder="250" />
        </label>
        <label className="field" style={{ flex: '0 0 170px' }}>
          <span>Charge below it (₹)</span>
          <input className="input" type="number" min="0" step="1" value={charge} onChange={(e) => setCharge(e.target.value)} placeholder="50" />
        </label>
        <button className="btn btn-primary" disabled={add.isPending}>Add band</button>
        <p className="muted small" style={{ flexBasis: '100%', margin: 0 }}>
          Leave "Up to" empty on the farthest band so it covers every longer distance. A band runs
          up to but not including its upper figure, so 0 to 5 and 5 to 15 fit together exactly.
        </p>
        {error && <div className="login-error" style={{ flexBasis: '100%' }}>{error}</div>}
      </form>

      {warning && <p className="notice" style={{ marginBottom: '1.25rem' }}>{warning}</p>}

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Distance</th>
              <th>Minimum order</th>
              <th>Charge below it</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {isLoading && <tr><td colSpan={5} className="muted">Loading…</td></tr>}
            {!isLoading && bands.length === 0 && (
              <tr><td colSpan={5} className="muted">No bands yet.</td></tr>
            )}
            {bands.map((b) => (
              <tr key={b.id}>
                <td data-label="Distance">{b.to_km === null ? `${b.from_km} km and above` : `${b.from_km} to ${b.to_km} km`}</td>
                <td data-label="Minimum order">{Number(b.minimum_order_value) > 0 ? `₹${b.minimum_order_value}` : <span className="muted">None</span>}</td>
                <td data-label="Charge below it">{Number(b.delivery_charge) > 0 ? `₹${b.delivery_charge}` : <span className="muted">Free</span>}</td>
                <td data-label="Status">{b.is_active ? 'In use' : <span className="muted">Turned off</span>}</td>
                <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                  <button
                    className="btn btn-ghost"
                    onClick={() =>
                      b.is_active
                        ? confirm({
                            title: 'Turn this band off?',
                            body: (
                              <p>
                                Distances it covers will have no band, so those orders fall back
                                to the customer's pincode terms. Check the warning above after
                                turning it off.
                              </p>
                            ),
                            confirmLabel: 'Turn off',
                            tone: 'danger',
                            onConfirm: () => toggle.mutate(b),
                          })
                        : toggle.mutate(b)
                    }
                  >
                    {b.is_active ? 'Turn off' : 'Turn on'}
                  </button>
                  <button
                    className="btn btn-ghost"
                    onClick={() =>
                      confirm({
                        title: 'Remove this band?',
                        body: (
                          <p>
                            Removing it can leave a gap in the distances covered, and an order
                            that falls into a gap is charged no delivery at all. Check the
                            warning above afterwards.
                          </p>
                        ),
                        confirmLabel: 'Remove band',
                        tone: 'danger',
                        onConfirm: () => remove.mutate(b),
                      })
                    }
                  >
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
