import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, apiList } from '../lib/api'
import type { Farmer } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'
import { SearchField, matchesSearch } from '../components/SearchField'

// Customers share the same account shape as farmers (id, phone, name, is_active).
type Customer = Farmer

export function Customers() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [resetting, setResetting] = useState<Customer | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['customers'],
    queryFn: () =>
      apiList<Customer>('/api/customers/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['customers'] })

  const confirm = useConfirm()
  const toggleActive = useMutation({
    mutationFn: (c: Customer) =>
      api(`/api/customers/${c.id}/`, { method: 'PATCH', body: { is_active: !c.is_active } }),
    onSuccess: refresh,
  })

  // Marks an account used to try the app out. Orders it places from then on are
  // recorded as tests and stay out of the ledger, the reports and the payouts.
  const toggleTest = useMutation({
    mutationFn: (c: Customer) =>
      api(`/api/customers/${c.id}/`, {
        method: 'PATCH',
        body: { is_test_account: !c.is_test_account },
      }),
    onSuccess: refresh,
  })

  const all = data ?? []
  const customers = all.filter((c) => matchesSearch([c.name, c.phone], search))

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Customers</h1>
          <p className="muted">
            Look up a customer to reset a forgotten password, or deactivate an account. Mark an
            account as a test one to keep its orders out of every money report.
          </p>
        </div>
      </header>

      <SearchField
        value={search}
        onChange={setSearch}
        placeholder="Search by mobile number or name"
        label="Search customers"
        showing={customers.length}
        total={all.length}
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
                <td data-label="Name">
                  <strong>{c.name || 'Unnamed'}</strong>
                </td>
                <td data-label="Mobile">{c.phone}</td>
                <td data-label="Status">
                  <span className={`pill ${c.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {c.is_active ? 'Active' : 'Inactive'}
                  </span>
                  {c.is_test_account && <span className="tag-test">Test account</span>}
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setResetting(c)}>
                    Reset password
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      c.is_active
                        ? confirm({
                            title: `Deactivate ${c.name || c.phone}?`,
                            body: <p>They will not be able to sign in or place orders. Past orders are kept.</p>,
                            confirmLabel: 'Deactivate customer',
                            tone: 'danger',
                            onConfirm: () => toggleActive.mutate(c),
                          })
                        : toggleActive.mutate(c)
                    }
                    disabled={toggleActive.isPending}
                  >
                    {c.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      confirm({
                        title: c.is_test_account
                          ? `Treat ${c.name || c.phone} as a real customer?`
                          : `Mark ${c.name || c.phone} as a test account?`,
                        body: c.is_test_account ? (
                          <p>Orders they place from now on will count in the money reports.</p>
                        ) : (
                          <p>
                            Orders they place from now on stay out of every money report, so the
                            office can try the app without moving a rupee. Orders already placed
                            are not changed.
                          </p>
                        ),
                        confirmLabel: c.is_test_account ? 'Treat as real' : 'Mark as test',
                        onConfirm: () => toggleTest.mutate(c),
                      })
                    }
                    disabled={toggleTest.isPending}
                    title="Orders from a test account are excluded from every money report"
                  >
                    {c.is_test_account ? 'Treat as real' : 'Mark as test'}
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
