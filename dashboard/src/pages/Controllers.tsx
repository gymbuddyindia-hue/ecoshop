import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Controller } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'

export function Controllers() {
  const qc = useQueryClient()
  const { user } = useAuth()
  const [adding, setAdding] = useState(false)
  const [resetting, setResetting] = useState<Controller | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['controllers'],
    queryFn: () => apiList<Controller>('/api/controllers/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['controllers'] })

  const confirm = useConfirm()
  const toggleActive = useMutation({
    mutationFn: (c: Controller) =>
      api(`/api/controllers/${c.id}/`, { method: 'PATCH', body: { is_active: !c.is_active } }),
    onSuccess: refresh,
  })

  if (isLoading) return <div className="page-state">Loading controllers…</div>
  if (error) return <div className="page-state error">Could not load controllers.</div>

  const controllers = data ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Controllers</h1>
          <p className="muted">
            Office staff who run Eco-Shop. Add a secondary controller, or reset a forgotten password.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setAdding(true)}>
          + Add controller
        </button>
      </header>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Mobile</th>
              <th>Role</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {controllers.map((c) => (
              <tr key={c.id}>
                <td>
                  <strong>{c.name || 'Unnamed'}</strong>
                  {c.id === user?.id && <span className="muted small"> (you)</span>}
                </td>
                <td>{c.phone}</td>
                <td>{c.role_display}</td>
                <td>
                  <span className={`pill ${c.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {c.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setResetting(c)}>
                    Reset password
                  </button>
                  {c.id !== user?.id && (
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() =>
                        c.is_active
                          ? confirm({
                              title: `Deactivate ${c.name || c.phone}?`,
                              body: (
                                <p>
                                  This office login stops working immediately. Make sure someone
                                  else can still sign in before you do this.
                                </p>
                              ),
                              confirmLabel: 'Deactivate login',
                              tone: 'danger',
                              onConfirm: () => toggleActive.mutate(c),
                            })
                          : toggleActive.mutate(c)
                      }
                      disabled={toggleActive.isPending}
                    >
                      {c.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {adding && <AddControllerModal onClose={() => setAdding(false)} onDone={refresh} />}
      {resetting && (
        <ResetPasswordModal controller={resetting} onClose={() => setResetting(null)} />
      )}
    </div>
  )
}

function AddControllerModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'primary' | 'secondary'>('secondary')

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/controllers/', { method: 'POST', body: { name, phone, password, role } }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="Add controller" onClose={onClose}>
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
        <span>Role</span>
        <select className="input" value={role} onChange={(e) => setRole(e.target.value as 'primary' | 'secondary')}>
          <option value="secondary">Secondary Controller</option>
          <option value="primary">Primary Controller</option>
        </select>
      </label>
      <label className="field">
        <span>Password (at least 6 characters)</span>
        <input className="input" type="text" value={password} onChange={(e) => setPassword(e.target.value)} />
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
          Add controller
        </button>
      </div>
    </Modal>
  )
}

function ResetPasswordModal({ controller, onClose }: { controller: Controller; onClose: () => void }) {
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/controllers/${controller.id}/reset-password/`, { method: 'POST', body: { password } }),
    onSuccess: () => setDone(true),
  })

  return (
    <Modal title={`Reset password: ${controller.name || controller.phone}`} onClose={onClose}>
      {done ? (
        <>
          <p>Password updated. Share the new password with this controller.</p>
          <div className="modal-actions">
            <button className="btn btn-primary" onClick={onClose}>
              Done
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="muted">Set a new password for this controller.</p>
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
