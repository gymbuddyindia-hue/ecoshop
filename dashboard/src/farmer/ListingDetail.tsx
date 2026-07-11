import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiUpload, ApiError } from '../lib/api'
import type { Listing } from '../lib/types'

const MAX_PHOTOS = 5

export function ListingDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')

  const { data: listing, isLoading } = useQuery({
    queryKey: ['listing', id],
    queryFn: () => api<Listing>(`/api/listings/${id}/`),
  })

  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setError('')
    setUploading(true)
    try {
      const form = new FormData()
      form.append('image', file)
      await apiUpload(`/api/listings/${id}/photos/`, form)
      await qc.invalidateQueries({ queryKey: ['listing', id] })
      qc.invalidateQueries({ queryKey: ['my-listings'] })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  if (isLoading || !listing) {
    return (
      <div className="shop">
        <header className="shop-header">
          <button className="back" onClick={() => nav('/my-listings')} aria-label="Back">‹</button>
          <div className="brand-line"><strong>Listing</strong></div>
          <span style={{ width: 34 }} />
        </header>
        <main className="shop-body"><p className="empty-state">Loading…</p></main>
      </div>
    )
  }

  const price = listing.approved_price ?? listing.proposed_price
  const isLive = listing.status === 'live'
  const pending = listing.photos.filter((p) => !p.is_approved).length

  return (
    <div className="shop">
      <header className="shop-header">
        <button className="back" onClick={() => nav('/my-listings')} aria-label="Back">‹</button>
        <div className="brand-line">
          <strong>{listing.item_name}</strong>
          <span>{listing.status.replace(/_/g, ' ')}</span>
        </div>
        <span style={{ width: 34 }} />
      </header>

      <main className="shop-body">
        <div className="order-card">
          <div className="head">
            <span>{listing.approved_price ? 'Selling at' : 'Proposed'} ₹{price}</span>
          </div>
          <div className="muted">Stock {listing.stock_qty} {listing.unit_name}</div>
          {listing.description && <p style={{ marginTop: '0.4rem' }}>{listing.description}</p>}
        </div>

        <h3 style={{ marginTop: '1rem' }}>Photos ({listing.photos.length}/{MAX_PHOTOS})</h3>
        {pending > 0 && (
          <p className="notice">
            {pending} photo{pending === 1 ? '' : 's'} awaiting office verification. They go live once
            approved.
          </p>
        )}

        {listing.photos.length === 0 ? (
          <p className="muted">Add up to {MAX_PHOTOS} clear photos so buyers can see your produce.</p>
        ) : (
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {listing.photos.map((p) => (
              <div key={p.id} style={{ position: 'relative' }}>
                <img
                  src={p.image}
                  alt=""
                  style={{ width: 96, height: 96, objectFit: 'cover', borderRadius: 'var(--radius)' }}
                />
                {!p.is_approved && (
                  <span
                    className="pill pill-pending"
                    style={{ position: 'absolute', bottom: 4, left: 4 }}
                  >
                    pending
                  </span>
                )}
              </div>
            ))}
          </div>
        )}

        {isLive && (
          <p className="muted" style={{ marginTop: '0.6rem', fontSize: 'var(--text-sm)' }}>
            This listing is live. A new photo is checked by the office and appears to buyers once
            approved.
          </p>
        )}

        {error && <p className="error-text">{error}</p>}

        <input ref={fileRef} type="file" accept="image/*" hidden onChange={onFile} />
        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.8rem', marginTop: '0.6rem' }}
          disabled={uploading || listing.photos.length >= MAX_PHOTOS}
          onClick={() => fileRef.current?.click()}
        >
          {uploading
            ? 'Uploading…'
            : listing.photos.length >= MAX_PHOTOS
              ? 'Photo limit reached'
              : '📷 Add photo'}
        </button>
      </main>
    </div>
  )
}
