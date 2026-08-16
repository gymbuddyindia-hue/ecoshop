import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Modal } from '../components/Modal'
import type { ApprovalRequest, ApprovalStatus } from '../lib/approvals'
import './table-page.css'
// The filter chips, the waiting-count chip and the warning paragraph are the
// same ones the Orders page uses; this queue is the other half of that work.
import './orders.css'
import './approvals.css'

/**
 * What is waiting on the Primary Controller.
 *
 * A few changes cannot be taken back: writing an order off, undoing a delivery,
 * removing a farmer or a pincode, and changing what delivery costs. Any
 * controller can ask for them; only the Primary Controller can allow them.
 *
 * The page is written for two readers. The Primary Controller sees a queue to
 * work through. Everyone else sees what they asked for and where it got to,
 * which is why the decided requests stay on the list instead of disappearing.
 */

type View = 'pending' | 'decided'

const STATUS_PILL: Record<ApprovalStatus, string> = {
  pending: 'pill-pending',
  approved: 'pill-live',
  rejected: 'pill-rejected',
  withdrawn: 'pill-pulled',
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function Approvals() {
  const qc = useQueryClient()
  const { user } = useAuth()
  const isPrimary = user?.role === 'primary'
  const [view, setView] = useState<View>('pending')
  const [deciding, setDeciding] = useState<{
    request: ApprovalRequest
    allow: boolean
  } | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['approvals'],
    queryFn: () => apiList<ApprovalRequest>('/api/approvals/'),
  })

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['approvals'] })
    // An allowed request changes an order, a farmer, a pincode or a charge, so
    // every page that reads one of those is now out of date.
    for (const key of ['orders', 'farmers', 'serviceable-areas', 'distance-bands', 'ledger']) {
      qc.invalidateQueries({ queryKey: [key] })
    }
  }

  const withdraw = useMutation({
    mutationFn: (request: ApprovalRequest) =>
      api(`/api/approvals/${request.id}/withdraw/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  const rows = useMemo(() => {
    const all = data ?? []
    return view === 'pending'
      ? all.filter((r) => r.status === 'pending')
      : all.filter((r) => r.status !== 'pending')
  }, [data, view])

  if (isLoading) return <div className="page-state">Loading approvals…</div>
  if (error) return <div className="page-state error">Could not load approvals.</div>

  const waiting = (data ?? []).filter((r) => r.status === 'pending').length

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Approvals</h1>
          <p className="muted">
            {isPrimary
              ? 'Changes another controller has asked for. Nothing on this list has happened yet. Allowing one carries it out straight away.'
              : 'Changes you and the other controllers have asked the Primary Controller to allow. Nothing happens until they do.'}
          </p>
        </div>
        {waiting > 0 && (
          <div className="head-chips">
            <span className="waiting-chip is-urgent">
              {waiting} waiting {waiting === 1 ? 'request' : 'requests'}
            </span>
          </div>
        )}
      </header>

      <div className="filter-row">
        <button
          className={`chip${view === 'pending' ? ' is-active' : ''}`}
          onClick={() => setView('pending')}
        >
          Waiting
        </button>
        <button
          className={`chip${view === 'decided' ? ' is-active' : ''}`}
          onClick={() => setView('decided')}
        >
          Already decided
        </button>
      </div>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>What is being asked</th>
              <th>Asked by</th>
              <th>Status</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td data-label="What is being asked">
                  <strong>{r.action_display}</strong>
                  <div className="approval-summary">{r.summary}</div>
                  {r.reason && <div className="muted small">Reason given: {r.reason}</div>}
                  {r.apply_error && (
                    <div className="approval-error">
                      Allowed, but nothing changed: {r.apply_error}
                    </div>
                  )}
                </td>
                <td data-label="Asked by">
                  {r.requested_by_name}
                  <div className="muted small">{formatDate(r.requested_at)}</div>
                </td>
                <td data-label="Status">
                  <span className={`pill ${STATUS_PILL[r.status]}`}>{r.status_display}</span>
                  {r.decided_by_name && r.status !== 'pending' && (
                    <div className="muted small">by {r.decided_by_name}</div>
                  )}
                  {r.decision_note && <div className="muted small">{r.decision_note}</div>}
                </td>
                <td className="row-actions">
                  {r.status === 'pending' && isPrimary && (
                    <>
                      <button
                        className="btn btn-primary btn-sm"
                        onClick={() => setDeciding({ request: r, allow: true })}
                      >
                        Allow
                      </button>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => setDeciding({ request: r, allow: false })}
                      >
                        Refuse
                      </button>
                    </>
                  )}
                  {r.status === 'pending' && r.requested_by === user?.id && (
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() => withdraw.mutate(r)}
                      disabled={withdraw.isPending}
                    >
                      Withdraw
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={4} className="empty">
                  {view === 'pending'
                    ? 'Nothing is waiting. Requests appear here when a controller asks to write off an order, undo a delivery, remove a farmer or a pincode, or change a delivery charge.'
                    : 'Nothing has been decided yet.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {deciding && (
        <DecisionModal
          request={deciding.request}
          allow={deciding.allow}
          onClose={() => setDeciding(null)}
          onDone={refresh}
        />
      )}
    </div>
  )
}

function DecisionModal({
  request,
  allow,
  onClose,
  onDone,
}: {
  request: ApprovalRequest
  allow: boolean
  onClose: () => void
  onDone: () => void
}) {
  const [note, setNote] = useState('')

  const mutation = useMutation({
    mutationFn: () =>
      api(`/api/approvals/${request.id}/${allow ? 'approve' : 'reject'}/`, {
        method: 'POST',
        body: { note: note.trim() },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  return (
    <Modal
      title={allow ? 'Allow this change?' : 'Refuse this change?'}
      onClose={onClose}
    >
      <p className="approval-summary">{request.summary}</p>
      {request.reason && <p className="muted">Reason given: {request.reason}</p>}
      <p className="muted">
        Asked by {request.requested_by_name} on {formatDate(request.requested_at)}.
      </p>

      <p className={allow ? 'void-warning' : 'muted'}>
        {allow
          ? 'This happens as soon as you allow it, and it cannot be taken back.'
          : 'Nothing changes. The request is closed and the record kept.'}
      </p>

      <label className="field">
        <span>Note (optional)</span>
        <input
          className="input"
          placeholder={allow ? 'e.g. Checked with the customer' : 'e.g. Order was genuine'}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          autoFocus
        />
      </label>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className={allow ? 'btn btn-primary' : 'btn btn-danger'}
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
        >
          {allow ? 'Yes, allow it' : 'Yes, refuse it'}
        </button>
      </div>
    </Modal>
  )
}
