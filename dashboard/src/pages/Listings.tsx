import { useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api, ApiError, apiList, apiUpload } from '../lib/api'
import { useAuth } from '../lib/auth'
import type {
  CatalogueItem,
  DeliveryOptionFlags,
  Farmer,
  Listing,
  ListingStatus,
} from '../lib/types'
import {
  DeliveryOptionsPicker,
  hasAnyOption,
  optionsOf,
} from './DeliveryOptionsPicker'
import { Modal } from '../components/Modal'
import './listings.css'
import { SearchField, matchesSearch } from '../components/SearchField'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'

const MAX_PHOTOS = 5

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
  const [sentForApproval, setSentForApproval] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<ListingStatus | 'all'>('all')
  const [editingOptions, setEditingOptions] = useState<Listing | null>(null)
  const [approving, setApproving] = useState<Listing | null>(null)
  const [pulling, setPulling] = useState<Listing | null>(null)
  const [managingPhotos, setManagingPhotos] = useState<Listing | null>(null)
  const [addingDept, setAddingDept] = useState(false)
  const [listingForFarmer, setListingForFarmer] = useState(false)

  const { data, isLoading, error } = useQuery({
    queryKey: ['listings'],
    queryFn: () => apiList<Listing>('/api/listings/'),
  })

  // The status chips narrow by state; the search narrows by name. Both at
  // once, because "Ravi's pending tomatoes" is a normal thing to want.
  const rows = useMemo(() => {
    if (!data) return []
    const byStatus = filter === 'all' ? data : data.filter((l) => l.status === filter)
    return byStatus.filter((l) =>
      matchesSearch([l.item_name, l.item_name_ml, l.seller_name, l.description], search),
    )
  }, [data, filter, search])

  const inFilter = useMemo(
    () => (filter === 'all' ? (data ?? []) : (data ?? []).filter((l) => l.status === filter)),
    [data, filter],
  )

  const refresh = () => qc.invalidateQueries({ queryKey: ['listings'] })

  const confirm = useConfirm()
  const [problem, setProblem] = useState('')

  // Deleting a listing entered by mistake. The server refuses one that has
  // sold, and says why, so that message is shown rather than swallowed.
  const removeListing = useMutation({
    mutationFn: (l: Listing) =>
      api(`/api/listings/${l.id}/`, { method: 'DELETE' }),
    onSuccess: (result) => {
      setProblem('')
      setSentForApproval(filedForApproval(result) ?? '')
      refresh()
    },
    onError: (e) =>
      setProblem(e instanceof ApiError ? e.message : 'Could not delete that listing.'),
  })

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

      {sentForApproval && (
        <ApprovalNotice message={sentForApproval} onDismiss={() => setSentForApproval('')} />
      )}
      {problem && <div className="login-error">{problem}</div>}

      <SearchField
        value={search}
        onChange={setSearch}
        placeholder="Search by item, farmer or description"
        label="Search listings"
        showing={rows.length}
        total={inFilter.length}
      />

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
              <th>Receiving</th>
              <th>Photos</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((l) => (
              <tr key={l.id}>
                <td data-label="Item">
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
                <td data-label="Seller">
                  {l.seller_name || `#${l.seller}`}
                  {l.listed_by && (
                    <div className="muted small" title="Listed by a controller on the farmer's behalf">
                      listed by {l.listed_by_name || 'office'}
                    </div>
                  )}
                </td>
                <td data-label="Proposed">₹{l.proposed_price}</td>
                <td data-label="Approved">{l.approved_price ? `₹${l.approved_price}` : <span className="muted">-</span>}</td>
                <td data-label="Stock">
                  {l.stock_qty} {l.unit_name}
                </td>
                <td data-label="Receiving">
                  <button
                    className="receiving-cell"
                    onClick={() => setEditingOptions(l)}
                    title="Choose how a customer can receive this"
                  >
                    {l.delivery_options.length === 0 ? (
                      <span className="pill pill-rejected">Not set</span>
                    ) : (
                      l.delivery_options.map((m) => (
                        <span key={m} className="receiving-tag">
                          {m === 'pickup_farmer' && 'Farm'}
                          {m === 'pickup_office' && 'Office'}
                          {m === 'home_delivery' && 'Delivery'}
                        </span>
                      ))
                    )}
                  </button>
                </td>
                <td data-label="Photos">
                  <button
                    className="photo-cell"
                    onClick={() => setManagingPhotos(l)}
                    title={`Add or remove photos for ${l.item_name}`}
                  >
                    {l.photos.slice(0, 3).map((p) => (
                      <img key={p.id} src={p.image} alt="" className="photo-mini" />
                    ))}
                    <span className="photo-count">
                      {l.photos.length === 0 ? '+ Add photos' : `${l.photos.length}/${MAX_PHOTOS}`}
                    </span>
                  </button>
                </td>
                <td data-label="Status">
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
                        onClick={() =>
                          confirm({
                            title: `Reject ${l.item_name}?`,
                            body: (
                              <p>
                                This turns down {l.seller_name || 'the farmer'}'s produce so it
                                never goes on sale. Tell them why, or they will not know to
                                correct it and list again.
                              </p>
                            ),
                            confirmLabel: 'Reject listing',
                            tone: 'danger',
                            onConfirm: () => reject.mutate(l),
                          })
                        }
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
                  {/* Only offered where it is actually possible. A listing that
                      has sold is part of a real order and of the ledger, and
                      the server refuses; showing the button anyway would just
                      teach the office that it sometimes fails. */}
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      confirm({
                        title: `Delete the listing for ${l.item_name}?`,
                        body: (
                          <>
                            <p>
                              For a listing entered by mistake. It disappears completely, unlike
                              Pull, which keeps it on the record and out of the shop.
                            </p>
                            <p>
                              A listing that has ever been bought cannot be deleted, because it is
                              part of a real order. Only the Primary Controller can allow this.
                            </p>
                          </>
                        ),
                        confirmLabel: 'Delete listing',
                        tone: 'danger',
                        onConfirm: () => removeListing.mutate(l),
                      })
                    }
                    disabled={removeListing.isPending}
                    title="Remove a listing entered by mistake"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={9} className="empty">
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
      {editingOptions && (
        <DeliveryOptionsModal
          listing={editingOptions}
          onClose={() => setEditingOptions(null)}
          onDone={refresh}
        />
      )}
      {pulling && (
        <PullModal listing={pulling} onClose={() => setPulling(null)} onDone={refresh} />
      )}
      {managingPhotos && (
        <PhotosModal
          listing={managingPhotos}
          onClose={() => setManagingPhotos(null)}
          onDone={refresh}
        />
      )}
      {addingDept && (
        <AddDepartmentItemModal
          onClose={() => setAddingDept(false)}
          onDone={refresh}
          onCreated={setManagingPhotos}
        />
      )}
      {listingForFarmer && (
        <ListForFarmerModal
          onClose={() => setListingForFarmer(false)}
          onDone={refresh}
          onCreated={setManagingPhotos}
        />
      )}
    </div>
  )
}

interface CreateModalProps {
  onClose: () => void
  onDone: () => void
  /** Hands the freshly created listing back so the photo dialog can open on it. */
  onCreated: (listing: Listing) => void
}

function ListForFarmerModal({ onClose, onDone, onCreated }: CreateModalProps) {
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
      api<Listing>('/api/listings/', {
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
    onSuccess: (listing) => {
      onDone()
      onClose()
      // Straight into the photo dialog: a listing without photos sells badly,
      // and the farmer may have handed the produce photos to the office.
      onCreated(listing)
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

function AddDepartmentItemModal({ onClose, onDone, onCreated }: CreateModalProps) {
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
      api<Listing>('/api/listings/', {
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
    onSuccess: (listing) => {
      onDone()
      onClose()
      onCreated(listing)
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

/**
 * Photo manager for any listing — the office's own department stock, produce it
 * listed for a farmer, or a farmer's own listing whose photos are poor or
 * missing. A controller's upload is trusted, so it is visible to customers at
 * once; a farmer's upload on a live listing arrives here pending and can be
 * approved or removed in place.
 */
function PhotosModal({ listing, onClose, onDone }: DialogProps) {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')

  // Re-read the one listing so the grid updates per upload without refetching
  // the whole table; the row we were opened from seeds it, so there is no flash.
  const { data: fresh } = useQuery({
    queryKey: ['listing', listing.id],
    queryFn: () => api<Listing>(`/api/listings/${listing.id}/`),
    initialData: listing,
  })
  const photos = fresh?.photos ?? []
  const full = photos.length >= MAX_PHOTOS

  const reload = async () => {
    await qc.invalidateQueries({ queryKey: ['listing', listing.id] })
    qc.invalidateQueries({ queryKey: ['pending-photos'] })
    onDone()
  }

  async function onFiles(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? [])
    e.target.value = ''
    if (files.length === 0) return
    setError('')
    setUploading(true)
    // Sequential, so the server's per-listing cap is applied to a known count
    // and a rejected file does not lose the ones already accepted.
    let room = MAX_PHOTOS - photos.length
    try {
      for (const file of files) {
        if (room === 0) {
          setError(`Only ${MAX_PHOTOS} photos per listing. The rest were not added.`)
          break
        }
        const form = new FormData()
        form.append('image', file)
        await apiUpload(`/api/listings/${listing.id}/photos/`, form)
        room -= 1
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Upload failed. Please try again.')
    } finally {
      setUploading(false)
      await reload()
    }
  }

  const approve = useMutation({
    mutationFn: (photoId: number) =>
      api(`/api/listings/${listing.id}/photos/${photoId}/approve/`, { method: 'POST' }),
    onSuccess: reload,
  })

  // The reject endpoint deletes the photo row and its file, which is exactly
  // what "remove" means here — it is not limited to unverified photos.
  const confirm = useConfirm()
  const remove = useMutation({
    mutationFn: (photoId: number) =>
      api(`/api/listings/${listing.id}/photos/${photoId}/reject/`, { method: 'POST' }),
    onSuccess: reload,
  })

  const busy = uploading || approve.isPending || remove.isPending

  return (
    <Modal title={`Photos: ${listing.item_name}`} onClose={onClose}>
      <p className="muted">
        {listing.is_department
          ? 'Department stock. Photos you add are shown to customers straight away.'
          : `Sold by ${listing.seller_name || `#${listing.seller}`}. Photos you add are shown to customers straight away.`}
      </p>

      {photos.length === 0 ? (
        <p className="muted">No photos yet. Up to {MAX_PHOTOS} clear photos of the produce.</p>
      ) : (
        <div className="photo-manage-grid">
          {photos.map((p) => (
            <figure className="photo-manage" key={p.id}>
              <img src={p.image} alt="" />
              {!p.is_approved && <span className="pill pill-pending">pending</span>}
              <div className="photo-manage-actions">
                {!p.is_approved && (
                  <button
                    className="btn btn-primary btn-sm"
                    onClick={() => approve.mutate(p.id)}
                    disabled={busy}
                  >
                    Approve
                  </button>
                )}
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() =>
                    confirm({
                      title: 'Remove this photo?',
                      body: <p>The photo is deleted and cannot be brought back.</p>,
                      confirmLabel: 'Remove photo',
                      tone: 'danger',
                      onConfirm: () => remove.mutate(p.id),
                    })
                  }
                  disabled={busy}
                >
                  Remove
                </button>
              </div>
            </figure>
          ))}
        </div>
      )}

      {error && <div className="login-error">{error}</div>}

      <input ref={fileRef} type="file" accept="image/*" multiple hidden onChange={onFiles} />
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Done
        </button>
        <button
          className="btn btn-primary"
          onClick={() => fileRef.current?.click()}
          disabled={busy || full}
        >
          {uploading ? 'Uploading…' : full ? 'Photo limit reached' : 'Add photos'}
        </button>
      </div>
    </Modal>
  )
}

function ApproveModal({ listing, onClose, onDone }: DialogProps) {
  const [price, setPrice] = useState(listing.approved_price ?? listing.proposed_price)
  // Approving is the moment somebody who knows the produce decides how it can
  // be handed over, so the two are asked together. A listing that went live
  // without them would be on sale with no way to receive it.
  const [options, setOptions] = useState<DeliveryOptionFlags>(optionsOf(listing))

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/listings/${listing.id}/approve/`, {
        method: 'POST',
        body: { approved_price: price, ...options },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })

  const live = listing.status === 'live'
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''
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

      <DeliveryOptionsPicker
        value={options}
        onChange={setOptions}
        sellerName={listing.seller_name}
        isDepartment={listing.is_department}
      />

      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !hasAnyOption(options)}
        >
          {live ? 'Update price' : 'Approve & go live'}
        </button>
      </div>
    </Modal>
  )
}

/**
 * Changing how a live listing can be handed over, without touching its price.
 *
 * This happens on its own: a farmer rings to say they cannot get to town this
 * week, and three options become one while the price stays exactly where it is.
 */
function DeliveryOptionsModal({ listing, onClose, onDone }: DialogProps) {
  const [options, setOptions] = useState<DeliveryOptionFlags>(optionsOf(listing))
  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/listings/${listing.id}/delivery-options/`, {
        method: 'POST',
        body: options,
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal title={`How can ${listing.item_name} be received?`} onClose={onClose}>
      <p className="muted">
        {listing.item_name} from {listing.seller_name}. This changes what customers are
        offered from now on. Orders already placed keep what was chosen then.
      </p>

      <DeliveryOptionsPicker
        value={options}
        onChange={setOptions}
        sellerName={listing.seller_name}
        isDepartment={listing.is_department}
      />

      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !hasAnyOption(options)}
        >
          Save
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
