import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList } from '../lib/api'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'
import type { Farmer } from '../lib/types'
import { Modal } from '../components/Modal'
import './table-page.css'
import { SearchField, matchesSearch } from '../components/SearchField'

export function Farmers() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [adding, setAdding] = useState(false)
  const [resetting, setResetting] = useState<Farmer | null>(null)
  const [editing, setEditing] = useState<Farmer | null>(null)
  const [sentForApproval, setSentForApproval] = useState('')

  const { data, isLoading, error } = useQuery({
    queryKey: ['farmers'],
    queryFn: () => apiList<Farmer>('/api/farmers/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['farmers'] })

  const confirm = useConfirm()
  // Deactivating is what the office calls removing a farmer, so only the
  // Primary Controller can complete it. Anyone else's click is sent to them,
  // and the banner is how they find that out.
  const toggleActive = useMutation({
    mutationFn: (f: Farmer) =>
      api(`/api/farmers/${f.id}/`, { method: 'PATCH', body: { is_active: !f.is_active } }),
    onSuccess: (result) => {
      setSentForApproval(filedForApproval(result) ?? '')
      refresh()
    },
  })

  if (isLoading) return <div className="page-state">Loading farmers…</div>
  if (error) return <div className="page-state error">Could not load farmers.</div>

  const all = data ?? []
  const farmers = all.filter((f) =>
    matchesSearch([f.name, f.phone, f.pickup_address, f.pickup_pincode], search),
  )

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

      {sentForApproval && (
        <ApprovalNotice message={sentForApproval} onDismiss={() => setSentForApproval('')} />
      )}

      <SearchField
        value={search}
        onChange={setSearch}
        placeholder="Search by name, mobile or pickup place"
        label="Search farmers"
        showing={farmers.length}
        total={all.length}
      />

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Mobile</th>
              <th>Pickup</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {farmers.map((f) => (
              <tr key={f.id}>
                <td data-label="Name">
                  <strong>{f.name || 'Unnamed'}</strong>
                </td>
                <td data-label="Mobile">{f.phone}</td>
                <td data-label="Pickup">
                  {f.pickup_pincode
                    ? `${f.pickup_pincode}${f.pickup_address ? `, ${f.pickup_address}` : ''}`
                    : <span className="muted">Not set</span>}
                </td>
                <td data-label="Status">
                  <span className={`pill ${f.is_active ? 'pill-live' : 'pill-pulled'}`}>
                    {f.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="row-actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setEditing(f)}>
                    Edit
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => setResetting(f)}>
                    Reset password
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      f.is_active
                        ? confirm({
                            title: `Deactivate ${f.name || f.phone}?`,
                            body: (
                              <>
                                <p>
                                  They will not be able to sign in, and their produce comes off
                                  sale. Past listings and orders are kept. You can activate them
                                  again at any time.
                                </p>
                                <p>
                                  Only the Primary Controller can remove a farmer. If you are not
                                  them, this is sent to them and nothing changes until they allow
                                  it.
                                </p>
                              </>
                            ),
                            confirmLabel: 'Deactivate farmer',
                            tone: 'danger',
                            onConfirm: () => toggleActive.mutate(f),
                          })
                        : toggleActive.mutate(f)
                    }
                    disabled={toggleActive.isPending}
                  >
                    {f.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
            {farmers.length === 0 && (
              <tr>
                <td colSpan={5} className="empty">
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
      {editing && (
        <EditFarmerModal
          farmer={editing}
          onClose={() => setEditing(null)}
          onDone={(result) => {
            setSentForApproval(filedForApproval(result) ?? '')
            refresh()
          }}
        />
      )}
    </div>
  )
}

function AddFarmerModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [pickupAddress, setPickupAddress] = useState('')
  const [pickupPincode, setPickupPincode] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/farmers/', {
        method: 'POST',
        body: {
          name,
          phone,
          password,
          pickup_address: pickupAddress,
          pickup_pincode: pickupPincode,
        },
      }),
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
      <h3 className="modal-subhead">Where they collect from</h3>
      <p className="muted">
        Used to work out the delivery charge on this farmer's produce, from how far they are from
        the customer. Leave blank and their produce is charged the customer's pincode terms
        instead, which is what happened before this existed.
      </p>
      <label className="field">
        <span>Pickup address (optional)</span>
        <input
          className="input"
          value={pickupAddress}
          onChange={(e) => setPickupAddress(e.target.value)}
          placeholder="House name, road"
        />
      </label>
      <label className="field">
        <span>Pickup pincode (optional)</span>
        <input
          className="input"
          inputMode="numeric"
          value={pickupPincode}
          onChange={(e) => setPickupPincode(e.target.value)}
          placeholder="676301"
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


function EditFarmerModal({
  farmer,
  onClose,
  onDone,
}: {
  farmer: Farmer
  onClose: () => void
  onDone: (result: unknown) => void
}) {
  const [name, setName] = useState(farmer.name ?? '')
  const [phone, setPhone] = useState(farmer.phone ?? '')
  const [address, setAddress] = useState(farmer.pickup_address ?? '')
  const [pincode, setPincode] = useState(farmer.pickup_pincode ?? '')

  const save = useMutation({
    mutationFn: () =>
      api(`/api/farmers/${farmer.id}/`, {
        method: 'PATCH',
        body: {
          name: name.trim(),
          phone: phone.trim(),
          pickup_address: address,
          pickup_pincode: pincode,
        },
      }),
    onSuccess: (result) => {
      onDone(result)
      onClose()
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''
  const phoneChanged = phone.trim() !== (farmer.phone ?? '')

  return (
    <Modal title={`Edit ${farmer.name || farmer.phone}`} onClose={onClose}>
      <label className="field">
        <span>Name</span>
        <input
          className="input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoFocus
        />
      </label>

      <label className="field">
        <span>Mobile number</span>
        <input
          className="input"
          inputMode="numeric"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      </label>

      {/* The mobile number is the farmer's login. Changing it is sometimes
          genuinely necessary, and it must never be done without knowing what
          it does to them. */}
      {phoneChanged && (
        <p className="void-warning">
          This is how {farmer.name || 'this farmer'} signs in. Changing it signs them out of their
          phone at once, and the old number will no longer work. Ring them and tell them the new
          number before you save this, or they will be locked out with no way to ask.
        </p>
      )}

      <h3 className="modal-subhead">Where they collect from</h3>
      <p className="muted">
        Delivery on what they sell is charged by how far this is from the customer. Leave it blank
        and their produce is charged the customer's pincode terms instead.
      </p>

      <label className="field">
        <span>Pickup address</span>
        <input
          className="input"
          value={address}
          onChange={(e) => setAddress(e.target.value)}
          placeholder="House name, road"
        />
      </label>

      <label className="field">
        <span>Pickup pincode</span>
        <input
          className="input"
          inputMode="numeric"
          value={pincode}
          onChange={(e) => setPincode(e.target.value)}
          placeholder="676301"
        />
      </label>

      <p className="notice">
        The pincode must also be listed on the Delivery areas page with its location recorded, or
        there is nothing to measure the distance from and the old terms apply.
      </p>

      <p className="muted">
        Only the Primary Controller can change a farmer's details. If you are not them, this is
        sent to them and nothing changes until they allow it.
      </p>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button className="btn btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save changes'}
        </button>
      </div>
    </Modal>
  )
}

