import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { CatalogueItem, Farmer, Listing, ListingStatus } from '../lib/types'
import { Modal } from '../components/Modal'
import './listings.css'

const FILTERS: { value: ListingStatus | 'all'; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'live', label: 'Live' },
  { value: 'out_of_stock', label: 'Out of stock' },
  { value: 'pulled', label: 'Pulled' },
  { value: 'rejected', label: 'Rejected' },
]

function statusLabel(s: ListingStatus): string {
  return s.replace(/_/g, ' ')
}

function pendingPhotoCount(l: Listing): number {
  return l.photos.filter((p) => !p.is_approved).length
}

export function Listings() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [filter, setFilter] = useState<ListingStatus | 'all'>('all')
  const [approving, setApproving] = useState<Listing | null>(null)
  const [pulling, setPulling] = useState<Listing | null>(null)
  const [addingDept, setAddingDept] = useState(false)
  const [listingForFarmer, setListingForFarmer] = useState(false)

  const { data, isLoading, error } = useQuery({
    queryKey: ['listings'],
    queryFn: () => apiList<Listing>('/api/listings/'),
  })

  const rows = useMemo(() => {
    if (!data) return []
    return filter === 'all' ? data : data.filter((l) => l.status === filter)
  }, [data, filter])

  const refresh = () => qc.invalidateQueries({ queryKey: ['listings'] })

  const reject = useMutation({
    mutationFn: (l: Listing) => api(`/api/listings/${l.id}/reject/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  if (isLoading) return <div className="page-state">Loading listings…</div>
  if (error) return <div className="page-state error">Could not load listings.</div>

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Listings</h1>
          <p className="muted">Approve and price farmer produce, or pull a listing from sale.</p>
        </div>
        <div className="head-actions">
          <button className="btn btn-ghost" onClick={() => setListingForFarmer(true)}>
            + List for a farmer
          </button>
          <button className="btn btn-primary" onClick={() => setAddingDept(true)}>
            + Add department item
          </button>
        </div>
      </header>

      <div className="filter-row">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            className={`chip${filter === f.value ? ' is-active' : ''}`}
            onClick={() => setFilter(f.value)}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Seller</th>
              <th>Proposed</th>
              <th>Approved</th>
              <th>Stock</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((l) => (
              <tr key={l.id}>
                <td>
                  <strong>{l.item_name}</strong>
                  {l.is_department && <span className="tag-dept">Dept</span>}
                  {pendingPhotoCount(l) > 0 && (
                    <span className="tag-photo" title="Photos awaiting verification">
                      {pendingPhotoCount(l)} photo{pendingPhotoCount(l) > 1 ? 's' : ''} to check
                    </span>
                  )}
                  <div className="muted small">{l.section.replace(/-/g, ' ')}</div>
                  {l.description && <div className="muted small listing-desc">{l.description}</div>}
                </td>
                <td>
                  {l.seller_name || `#${l.seller}`}
                  {l.listed_by && (
                    <div className="muted small" title="Listed by a controller on the farmer's behalf">
                      listed by {l.listed_by_name || 'office'}
                    </div>
                  )}
                </td>
                <td>₹{l.proposed_price}</td>
                <td>{l.approved_price ? `₹${l.approved_price}` : <span className="muted">-</span>}</td>
                <td>
                  {l.stock_qty} {l.unit_name}
                </td>
                <td>
                  <span className={`pill pill-${l.status}`}>{statusLabel(l.status)}</span>
                </td>
                <td className="row-actions">
                  {l.status === 'pending' && (
                    <>
                      <button className="btn btn-primary btn-sm" onClick={() => setApproving(l)}>
                        Approve
                      </button>
                      <button
                        className="btn btn-ghost btn-sm"
                        onClick={() => reject.mutate(l)}
                        disabled={reject.isPending}
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {(l.status === 'live' || l.status === 'out_of_stock') && (
                    <>
                      {user?.role === 'primary' && (
                        <button className="btn btn-ghost btn-sm" onClick={() => setApproving(l)}>
                          Re-price
                        </button>
                      )}
                      <button className="btn btn-danger btn-sm" onClick={() => setPulling(l)}>
                        Pull
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} className="empty">
                  No listings in this view.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {approving && (
        <ApproveModal listing={approving} onClose={() => setApproving(null)} onDone={refresh} />
      )}
      {pulling && (
        <PullModal listing={pulling} onClose={() => setPulling(null)} onDone={refresh} />
      )}
      {addingDept && (
        <AddDepartmentItemModal onClose={() => setAddingDept(false)} onDone={refresh} />
      )}
      {listingForFarmer && (
        <ListForFarmerModal onClose={() => setListingForFarmer(false)} onDone={refresh} />
      )}
    </div>
  )
}

function ListForFarmerModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { data: farmers } = useQuery({
    queryKey: ['farmers'],
    queryFn: () => apiList<Farmer>('/api/farmers/'),
  })
  const { data: items } = useQuery({
    queryKey: ['items'],
    queryFn: () => apiList<CatalogueItem>('/api/catalogue/items/'),
  })
  const [farmerId, setFarmerId] = useState<number | ''>('')
  const [itemId, setItemId] = useState<number | ''>('')
  const [price, setPrice] = useState('')
  const [stock, setStock] = useState('')
  const [description, setDescription] = useState('')

  const selected = items?.find((it) => it.id === itemId)
  const activeFarmers = (farmers ?? []).filter((f) => f.is_active)

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/listings/', {
        method: 'POST',
        body: {
          catalogue_item: itemId,
          unit: selected?.default_unit,
          proposed_price: price,
          stock_qty: stock,
          description,
          on_behalf_of: farmerId,
        },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="List produce for a farmer" onClose={onClose}>
      <p className="muted">
        For farmers who cannot use the app. The produce is sold as theirs and their share is paid
        as usual; it goes live immediately at the price you set.
      </p>
      <label className="field">
        <span>Farmer</span>
        <select className="input" value={farmerId} onChange={(e) => setFarmerId(Number(e.target.value))}>
          <option value="">Choose a farmer…</option>
          {activeFarmers.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name || f.phone} ({f.phone})
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Item</span>
        <select className="input" value={itemId} onChange={(e) => setItemId(Number(e.target.value))}>
          <option value="">Choose an item…</option>
          {(items ?? []).map((it) => (
            <option key={it.id} value={it.id}>
              {it.name_en} ({it.section_name})
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Price (₹)</span>
        <input className="input" type="number" step="0.01" min="0" value={price}
          onChange={(e) => setPrice(e.target.value)} />
      </label>
      <label className="field">
        <span>Stock quantity</span>
        <input className="input" type="number" step="0.01" min="0" value={stock}
          onChange={(e) => setStock(e.target.value)} />
      </label>
      <label className="field">
        <span>Description (optional)</span>
        <textarea className="input" rows={2}
          placeholder="How it is packed or delivered, variety, freshness…"
          value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !farmerId || !itemId || !price || !stock}
        >
          List for farmer
        </button>
      </div>
    </Modal>
  )
}

function AddDepartmentItemModal({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { data: items } = useQuery({
    queryKey: ['items'],
    queryFn: () => apiList<CatalogueItem>('/api/catalogue/items/'),
  })
  const [itemId, setItemId] = useState<number | ''>('')
  const [price, setPrice] = useState('')
  const [stock, setStock] = useState('')
  const [description, setDescription] = useState('')

  const selected = items?.find((it) => it.id === itemId)

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/listings/', {
        method: 'POST',
        body: {
          catalogue_item: itemId,
          unit: selected?.default_unit,
          proposed_price: price,
          stock_qty: stock,
          description,
          is_department: true,
        },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title="Add department item" onClose={onClose}>
      <p className="muted">
        Department stock you list goes live immediately at the price you set (100% to the
        department).
      </p>
      <label className="field">
        <span>Item</span>
        <select className="input" value={itemId} onChange={(e) => setItemId(Number(e.target.value))}>
          <option value="">Choose an item…</option>
          {(items ?? []).map((it) => (
            <option key={it.id} value={it.id}>
              {it.name_en} ({it.section_name})
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Price (₹)</span>
        <input className="input" type="number" step="0.01" min="0" value={price}
          onChange={(e) => setPrice(e.target.value)} />
      </label>
      <label className="field">
        <span>Stock quantity</span>
        <input className="input" type="number" step="0.01" min="0" value={stock}
          onChange={(e) => setStock(e.target.value)} />
      </label>
      <label className="field">
        <span>Description (optional)</span>
        <textarea className="input" rows={2}
          placeholder="How it is packed or delivered, variety, freshness…"
          value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !itemId || !price || !stock}
        >
          List item
        </button>
      </div>
    </Modal>
  )
}

interface DialogProps {
  listing: Listing
  onClose: () => void
  onDone: () => void
}

function ApproveModal({ listing, onClose, onDone }: DialogProps) {
  const [price, setPrice] = useState(listing.approved_price ?? listing.proposed_price)
  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/listings/${listing.id}/approve/`, {
        method: 'POST',
        body: { approved_price: price },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })

  const live = listing.status === 'live'
  return (
    <Modal title={live ? 'Re-price listing' : 'Approve & set price'} onClose={onClose}>
      <p className="muted">
        {listing.item_name} · proposed ₹{listing.proposed_price} by {listing.seller_name}
      </p>
      <label className="field">
        <span>Final price (₹)</span>
        <input
          className="input"
          type="number"
          step="0.01"
          min="0"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          autoFocus
        />
      </label>
      {mutation.isError && <div className="login-error">Could not save. Check the price.</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button className="btn btn-primary" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
          {live ? 'Update price' : 'Approve & go live'}
        </button>
      </div>
    </Modal>
  )
}

function PullModal({ listing, onClose, onDone }: DialogProps) {
  const [reason, setReason] = useState('')
  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/listings/${listing.id}/pull/`, { method: 'POST', body: { reason } }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })

  return (
    <Modal title="Pull listing from sale" onClose={onClose}>
      <p className="muted">
        {listing.item_name} by {listing.seller_name} will be hidden from customers. The record is
        kept; this is a soft delist.
      </p>
      <label className="field">
        <span>Reason (kept in the action log)</span>
        <input
          className="input"
          placeholder="e.g. Farmer requested removal"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          autoFocus
        />
      </label>
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-danger"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || reason.trim().length === 0}
        >
          Pull listing
        </button>
      </div>
    </Modal>
  )
}
