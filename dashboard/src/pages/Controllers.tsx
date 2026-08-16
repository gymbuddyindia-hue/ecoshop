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
  const [problem, setProblem] = useState('')

  const toggleActive = useMutation({
    mutationFn: (c: Controller) =>
      api(`/api/controllers/${c.id}/`, { method: 'PATCH', body: { is_active: !c.is_active } }),
    onSuccess: () => {
      setProblem('')
      refresh()
    },
    onError: (e) => setProblem(e instanceof ApiError ? e.message : 'Could not change that.'),
  })

  // Who is answerable for the corrections nobody else can make. Kept on this
  // page rather than hidden in the database, because the office needs to be
  // able to hand the role over when someone leaves or goes on long leave.
  const setRole = useMutation({
    mutationFn: ({ c, role }: { c: Controller; role: 'primary' | 'secondary' }) =>
      api(`/api/controllers/${c.id}/`, { method: 'PATCH', body: { role } }),
    onSuccess: () => {
      setProblem('')
      refresh()
    },
    onError: (e) => setProblem(e instanceof ApiError ? e.message : 'Could not change the role.'),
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
            Office staff who run Eco-Shop. Add a controller, change who is Primary, or reset a
            forgotten password.
          </p>
          <p className="muted">
            Only a Primary Controller can allow an order to be written off, a delivery to be
            undone, a farmer or pincode to be removed, or a delivery charge to be changed. Keep at
            least two, so the work does not stop when one of them is away.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setAdding(true)}>
          + Add controller
        </button>
      </header>

      {problem && <div className="login-error" style={{ marginBottom: '1rem' }}>{problem}</div>}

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
                <td data-label="Name">
                  <strong>{c.name || 'Unnamed'}</strong>
                  {c.id === user?.id && <span className="muted small"> (you)</span>}
                </td>
                <td data-label="Mobile">{c.phone}</td>
                <td data-label="Role">{c.role_display}</td>
                <td data-label="Status">
                  <span className={`pill ${c.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {c.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="row-actions">
                  {c.is_active && (
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() =>
                        confirm({
                          title:
                            c.role === 'primary'
                              ? `Make ${c.name || c.phone} a Secondary Controller?`
                              : `Make ${c.name || c.phone} a Primary Controller?`,
                          body:
                            c.role === 'primary' ? (
                              <p>
                                They will no longer be able to allow write-offs, delivery
                                corrections, farmer or pincode removals, or charge changes. They
                                can still ask for them.
                              </p>
                            ) : (
                              <>
                                <p>
                                  They will be able to allow write-offs, delivery corrections,
                                  farmer and pincode removals, and charge changes. That includes
                                  taking money out of the department's reports.
                                </p>
                                <p>Give this only to someone answerable for the money.</p>
                              </>
                            ),
                          confirmLabel:
                            c.role === 'primary' ? 'Make Secondary' : 'Make Primary',
                          tone: c.role === 'primary' ? 'danger' : 'primary',
                          onConfirm: () =>
                            setRole.mutate({
                              c,
                              role: c.role === 'primary' ? 'secondary' : 'primary',
                            }),
                        })
                      }
                      disabled={setRole.isPending}
                      title={
                        c.role === 'primary'
                          ? 'Step this person down to Secondary Controller'
                          : 'Let this person allow write-offs and charge changes'
                      }
                    >
                      {c.role === 'primary' ? 'Make Secondary' : 'Make Primary'}
                    </button>
                  )}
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
