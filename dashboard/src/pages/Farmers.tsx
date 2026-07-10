import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList } from '../lib/api'
import type { Farmer } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'

export function Farmers() {
  const qc = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [resetting, setResetting] = useState<Farmer | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['farmers'],
    queryFn: () => apiList<Farmer>('/api/farmers/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['farmers'] })

  const toggleActive = useMutation({
    mutationFn: (f: Farmer) =>
      api(`/api/farmers/${f.id}/`, { method: 'PATCH', body: { is_active: !f.is_active } }),
    onSuccess: refresh,
  })

  if (isLoading) return <div className="page-state">Loading farmers…</div>
  if (error) return <div className="page-state error">Could not load farmers.</div>

  const farmers = data ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Farmers</h1>
          <p className="muted">Add and manage farmer accounts. Forgotten passwords are reset here.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setAdding(true)}>
          + Add farmer
        </button>
      </header>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Mobile</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {farmers.map((f) => (
              <tr key={f.id}>
                <td>
                  <strong>{f.name || 'Unnamed'}</strong>
                </td>
                <td>{f.phone}</td>
                <td>
                  <span className={`pill ${f.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {f.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setResetting(f)}>
                    Reset password
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => toggleActive.mutate(f)}
                    disabled={toggleActive.isPending}
                  >
                    {f.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
            {farmers.length === 0 && (
              <tr>
                <td colSpan={4} className="empty">
                  No farmers yet. Add the first one.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {adding && <AddFarmerModal onClose={() => setAdding(false)} onDone={refresh} />}
      {resetting && (
        <ResetPasswordModal farmer={resetting} onClose={() => setResetting(null)} />
      )}
    </div>
  )
}

function AddFarmerModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/farmers/', { method: 'POST', body: { name, phone, password } }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })

  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="Add farmer" onClose={onClose}>
      <label className="field">
        <span>Name</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
      </label>
      <label className="field">
        <span>Mobile number</span>
        <input
          className="input"
          inputMode="numeric"
          placeholder="9XXXXXXXXX"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      </label>
      <label className="field">
        <span>Password (at least 6 characters)</span>
        <input
          className="input"
          type="text"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !phone || password.length < 6}
        >
          Add farmer
        </button>
      </div>
    </Modal>
  )
}

function ResetPasswordModal({ farmer, onClose }: { farmer: Farmer; onClose: () => void }) {
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/farmers/${farmer.id}/reset-password/`, { method: 'POST', body: { password } }),
    onSuccess: () => setDone(true),
  })

  return (
    <Modal title={`Reset password: ${farmer.name || farmer.phone}`} onClose={onClose}>
      {done ? (
        <>
          <p>Password updated. Share the new password with the farmer.</p>
          <div className="modal-actions">
            <button className="btn btn-primary" onClick={onClose}>
              Done
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="muted">
            Set a new password for this farmer (for example when they call the office having
            forgotten theirs).
          </p>
          <label className="field">
            <span>New password (at least 6 characters)</span>
            <input
              className="input"
              type="text"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoFocus
            />
          </label>
          <div className="modal-actions">
            <button className="btn btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={() => mutation.mutate()}
              disabled={mutation.isPending || password.length < 6}
            >
              Update password
            </button>
          </div>
        </>
      )}
    </Modal>
  )
}
