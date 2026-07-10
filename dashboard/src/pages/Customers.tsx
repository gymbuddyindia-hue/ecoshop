import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList } from '../lib/api'
import type { Farmer } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'

// Customers share the same account shape as farmers (id, phone, name, is_active).
type Customer = Farmer

export function Customers() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [resetting, setResetting] = useState<Customer | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['customers', search],
    queryFn: () =>
      apiList<Customer>(`/api/customers/${search ? `?q=${encodeURIComponent(search)}` : ''}`),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['customers'] })

  const toggleActive = useMutation({
    mutationFn: (c: Customer) =>
      api(`/api/customers/${c.id}/`, { method: 'PATCH', body: { is_active: !c.is_active } }),
    onSuccess: refresh,
  })

  const customers = data ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Customers</h1>
          <p className="muted">
            Look up a customer to reset a forgotten password, or deactivate an account.
          </p>
        </div>
      </header>

      <input
        className="input"
        style={{ maxWidth: 360, marginBottom: '1.25rem' }}
        type="search"
        placeholder="Search by mobile number or name..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        aria-label="Search customers"
      />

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
            {customers.map((c) => (
              <tr key={c.id}>
                <td>
                  <strong>{c.name || 'Unnamed'}</strong>
                </td>
                <td>{c.phone}</td>
                <td>
                  <span className={`pill ${c.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {c.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setResetting(c)}>
                    Reset password
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => toggleActive.mutate(c)}
                    disabled={toggleActive.isPending}
                  >
                    {c.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
            {!isLoading && customers.length === 0 && (
              <tr>
                <td colSpan={4} className="empty">
                  {search ? 'No customers match that search.' : 'No customers yet.'}
                </td>
              </tr>
            )}
            {error && (
              <tr>
                <td colSpan={4} className="empty">
                  Could not load customers.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {resetting && (
        <ResetPasswordModal customer={resetting} onClose={() => setResetting(null)} />
      )}
    </div>
  )
}

function ResetPasswordModal({ customer, onClose }: { customer: Customer; onClose: () => void }) {
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/customers/${customer.id}/reset-password/`, {
        method: 'POST',
        body: { password },
      }),
    onSuccess: () => setDone(true),
  })

  return (
    <Modal title={`Reset password: ${customer.name || customer.phone}`} onClose={onClose}>
      {done ? (
        <>
          <p>Password updated. Share the new password with the customer.</p>
          <div className="modal-actions">
            <button className="btn btn-primary" onClick={onClose}>
              Done
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="muted">
            Set a new password for this customer (for example when they call the office having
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
