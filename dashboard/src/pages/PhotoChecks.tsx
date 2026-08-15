import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useConfirm } from '../components/Confirm'
import { api } from '../lib/api'
import type { PendingPhoto } from '../lib/types'
import './photo-checks.css'

export function PhotoChecks() {
  const qc = useQueryClient()

  const { data, isLoading, error } = useQuery({
    queryKey: ['pending-photos'],
    queryFn: () => api<PendingPhoto[]>('/api/listings/pending-photos/'),
  })

  const refresh = () => qc.invalidateQueries({ queryKey: ['pending-photos'] })

  const approve = useMutation({
    mutationFn: (p: PendingPhoto) =>
      api(`/api/listings/${p.listing}/photos/${p.id}/approve/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  const confirm = useConfirm()
  const reject = useMutation({
    mutationFn: (p: PendingPhoto) =>
      api(`/api/listings/${p.listing}/photos/${p.id}/reject/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  if (isLoading) return <div className="page-state">Loading photos…</div>
  if (error) return <div className="page-state error">Could not load photos.</div>

  const photos = data ?? []
  const busy = approve.isPending || reject.isPending

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Photo checks</h1>
          <p className="muted">
            Photos sellers added to live listings. Approve to make a photo visible to
            customers, or reject to remove it.
          </p>
        </div>
      </header>

      {photos.length === 0 ? (
        <div className="card">
          <div className="empty" style={{ padding: '2rem', textAlign: 'center' }}>
            No photos waiting for verification.
          </div>
        </div>
      ) : (
        <div className="photo-grid">
          {photos.map((p) => (
            <div className="photo-card card" key={p.id}>
              <img className="photo-thumb" src={p.image} alt={p.item_name} />
              <div className="photo-meta">
                <strong>{p.item_name}</strong>
                <span className="muted small">by {p.seller_name}</span>
              </div>
              <div className="photo-actions">
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => approve.mutate(p)}
                  disabled={busy}
                >
                  Approve
                </button>
                <button
                  className="btn btn-danger btn-sm"
                  onClick={() =>
                    confirm({
                      title: 'Reject this photo?',
                      body: (
                        <p>
                          The photo is removed from the listing and cannot be brought back. The
                          farmer would have to take and upload it again.
                        </p>
                      ),
                      confirmLabel: 'Reject photo',
                      tone: 'danger',
                      onConfirm: () => reject.mutate(p),
                    })
                  }
                  disabled={busy}
                >
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
