import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList } from '../lib/api'
import type { ServiceableArea } from '../lib/types'
import './table-page.css'

export function DeliveryAreas() {
  const qc = useQueryClient()
  const [pincode, setPincode] = useState('')
  const [placeName, setPlaceName] = useState('')
  const [error, setError] = useState('')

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

  const toggle = useMutation({
    mutationFn: (a: ServiceableArea) =>
      api(`/api/orders/serviceable-areas/${a.id}/`, {
        method: 'PATCH',
        body: { is_active: !a.is_active },
      }),
    onSuccess: refresh,
  })

  const remove = useMutation({
    mutationFn: (a: ServiceableArea) =>
      api(`/api/orders/serviceable-areas/${a.id}/`, { method: 'DELETE' }),
    onSuccess: refresh,
  })

  const areas = data ?? []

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
            Customers can only order to these pincodes. Add the areas the department delivers to.
          </p>
        </div>
      </header>

      <form className="card" style={{ padding: '1rem', marginBottom: '1.25rem', display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={onAdd}>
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
        {error && <div className="login-error" style={{ flexBasis: '100%' }}>{error}</div>}
      </form>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Pincode</th>
              <th>Place</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {areas.map((a) => (
              <tr key={a.id}>
                <td><strong>{a.pincode}</strong></td>
                <td>{a.place_name || <span className="muted">-</span>}</td>
                <td>
                  <span className={`pill ${a.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {a.is_active ? 'Delivering' : 'Paused'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => toggle.mutate(a)} disabled={toggle.isPending}>
                    {a.is_active ? 'Pause' : 'Resume'}
                  </button>
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={() => { if (window.confirm(`Remove pincode ${a.pincode}?`)) remove.mutate(a) }}
                  >
                    Remove
                  </button>
                </td>
              </tr>
            ))}
            {!isLoading && areas.length === 0 && (
              <tr><td colSpan={4} className="empty">No delivery areas yet. Add the first pincode above.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
