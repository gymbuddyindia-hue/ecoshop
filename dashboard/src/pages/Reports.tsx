import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList, tokenStore } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ApprovalNotice } from '../components/ApprovalNotice'
import { filedForApproval } from '../lib/approvals'
import { Modal } from '../components/Modal'
import type {
  CommissionRatio,
  LedgerReport,
  Payout,
  PayoutMethod,
  PayoutRow,
  Section,
} from '../lib/types'
import './table-page.css'
import './reports.css'

type Tab = 'ledger' | 'payouts'

interface Filters {
  date_from: string
  date_to: string
  payment_mode: string
  section: string
}

const EMPTY: Filters = { date_from: '', date_to: '', payment_mode: '', section: '' }

const PAYMENT_MODES = [
  { value: '', label: 'All payment modes' },
  { value: 'prepaid', label: 'Prepaid (Razorpay)' },
  { value: 'cod_upi', label: 'COD: UPI at delivery' },
  { value: 'cod_cash', label: 'COD: cash at delivery' },
]

function toQuery(filters: Filters): string {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([k, v]) => {
    if (v) params.set(k, v)
  })
  const s = params.toString()
  return s ? `?${s}` : ''
}

function money(value: number | string): string {
  const n = Number(value)
  return Number.isNaN(n) ? '-' : `₹${n.toFixed(2)}`
}

export function Reports() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('ledger')
  const [draft, setDraft] = useState<Filters>(EMPTY)
  const [filters, setFilters] = useState<Filters>(EMPTY)
  const [verify, setVerify] = useState<string>('')
  const [changingRatio, setChangingRatio] = useState(false)
  const query = useMemo(() => toQuery(filters), [filters])

  const sections = useQuery({
    queryKey: ['sections'],
    queryFn: () => apiList<Section>('/api/catalogue/sections/'),
  })
  const ratio = useQuery({
    queryKey: ['ratio-current'],
    queryFn: () => api<CommissionRatio>('/api/ledger/commission-ratios/current/'),
  })
  const report = useQuery({
    queryKey: ['ledger', query],
    queryFn: () => api<LedgerReport>(`/api/ledger/entries/${query}`),
  })
  const payouts = useQuery({
    queryKey: ['payouts', query],
    queryFn: () => api<PayoutRow[]>(`/api/ledger/entries/payout/${query}`),
    enabled: tab === 'payouts',
  })

  async function exportCsv() {
    const res = await fetch(`/api/ledger/entries/export/${query}`, {
      headers: { Authorization: `Bearer ${tokenStore.access}` },
    })
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'ledger.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  async function runVerify() {
    setVerify('checking')
    const result = await api<{ valid: boolean; broken_at: number | null }>(
      '/api/ledger/entries/verify/',
    )
    setVerify(result.valid ? 'valid' : `broken at #${result.broken_at}`)
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Reports</h1>
          <p className="muted">
            The immutable ledger and the farmer payout sheet. Current split:{' '}
            {ratio.data ? `${ratio.data.department_pct}% department / ${ratio.data.farmer_pct}% farmer` : '...'}
            {user?.role === 'primary' && ratio.data && (
              <button className="link-btn" onClick={() => setChangingRatio(true)}>
                Change split
              </button>
            )}
          </p>
        </div>
        <div className="row-actions">
          <button className="btn btn-ghost" onClick={runVerify}>
            Verify ledger
          </button>
          <button className="btn btn-primary" onClick={exportCsv}>
            Export CSV
          </button>
        </div>
      </header>

      {changingRatio && ratio.data && (
        <ChangeRatioModal
          current={ratio.data}
          onClose={() => setChangingRatio(false)}
          onDone={() => qc.invalidateQueries({ queryKey: ['ratio-current'] })}
        />
      )}

      {verify && (
        <div className={`verify-banner ${verify === 'valid' ? 'ok' : verify === 'checking' ? '' : 'bad'}`}>
          {verify === 'valid'
            ? 'Ledger intact: the hash chain is unbroken, no entry has been tampered with.'
            : verify === 'checking'
              ? 'Checking the hash chain...'
              : `Tamper detected: ${verify}.`}
        </div>
      )}

      <DepartmentUpiCard />

      <div className="filter-bar card">
        <label className="filter-field">
          <span>From</span>
          <input className="input" type="date" value={draft.date_from}
            onChange={(e) => setDraft({ ...draft, date_from: e.target.value })} />
        </label>
        <label className="filter-field">
          <span>To</span>
          <input className="input" type="date" value={draft.date_to}
            onChange={(e) => setDraft({ ...draft, date_to: e.target.value })} />
        </label>
        <label className="filter-field">
          <span>Payment</span>
          <select className="input" value={draft.payment_mode}
            onChange={(e) => setDraft({ ...draft, payment_mode: e.target.value })}>
            {PAYMENT_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
          </select>
        </label>
        <label className="filter-field">
          <span>Section</span>
          <select className="input" value={draft.section}
            onChange={(e) => setDraft({ ...draft, section: e.target.value })}>
            <option value="">All sections</option>
            {(sections.data ?? []).map((s) => <option key={s.id} value={s.slug}>{s.name_en}</option>)}
          </select>
        </label>
        <div className="filter-actions">
          <button className="btn btn-primary" onClick={() => setFilters(draft)}>Apply</button>
          <button className="btn btn-ghost" onClick={() => { setDraft(EMPTY); setFilters(EMPTY) }}>Clear</button>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab${tab === 'ledger' ? ' is-active' : ''}`} onClick={() => setTab('ledger')}>
          Ledger
        </button>
        <button className={`tab${tab === 'payouts' ? ' is-active' : ''}`} onClick={() => setTab('payouts')}>
          Payout sheet
        </button>
      </div>

      {tab === 'ledger' ? (
        <LedgerView report={report.data} loading={report.isLoading} />
      ) : (
        <PayoutView
          rows={payouts.data}
          loading={payouts.isLoading}
          onRefresh={() => {
            qc.invalidateQueries({ queryKey: ['payouts'] })
            qc.invalidateQueries({ queryKey: ['approvals'] })
          }}
        />
      )}
    </div>
  )
}

function LedgerView({ report, loading }: { report?: LedgerReport; loading: boolean }) {
  if (loading) return <div className="page-state">Loading ledger…</div>
  if (!report) return <div className="page-state error">Could not load the ledger.</div>

  return (
    <>
      <div className="totals">
        <Total label="Gross collected" value={money(report.totals.gross)} />
        <Total label="Department share" value={money(report.totals.department)} />
        <Total label="Farmer share" value={money(report.totals.farmer)} accent />
        <Total label="Entries" value={String(report.count)} />
      </div>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Item</th>
              <th>Seller</th>
              <th>Gross</th>
              <th>Department</th>
              <th>Farmer</th>
              <th>Payment</th>
            </tr>
          </thead>
          <tbody>
            {report.entries.map((e) => (
              <tr key={e.id}>
                <td data-label="Date">{new Date(e.timestamp).toLocaleDateString('en-IN')}</td>
                <td data-label="Item"><strong>{e.item_name}</strong></td>
                <td data-label="Seller">{e.seller_name || `#${e.seller}`}</td>
                <td data-label="Gross">{money(e.gross_amount)}</td>
                <td data-label="Department">{money(e.department_share)}</td>
                <td data-label="Farmer">{money(e.farmer_share)}</td>
                <td className="small" data-label="Payment">{e.payment_mode}</td>
              </tr>
            ))}
            {report.entries.length === 0 && (
              <tr><td colSpan={7} className="empty">No ledger entries for these filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  )
}

/**
 * What each farmer is owed, and what they have already been given.
 *
 * The sheet used to show only what was earned in the filtered period, with no
 * record of any payment. Come the second month the office read the same total
 * again and the only way to know what had been settled was to remember which
 * dates were already covered. Now every payment is written down, and the
 * number that matters is the difference.
 */
function PayoutView({
  rows,
  loading,
  onRefresh,
}: {
  rows?: PayoutRow[]
  loading: boolean
  onRefresh: () => void
}) {
  const [paying, setPaying] = useState<PayoutRow | null>(null)
  const [history, setHistory] = useState<PayoutRow | null>(null)
  const [notice, setNotice] = useState('')

  if (loading) return <div className="page-state">Loading payouts…</div>
  const list = rows ?? []
  const outstanding = list.reduce((sum, r) => sum + Number(r.outstanding), 0)

  return (
    <>
      {notice && <ApprovalNotice message={notice} onDismiss={() => setNotice('')} />}

      <p className="muted" style={{ marginBottom: '0.75rem' }}>
        These totals are for all time, not the dates chosen above. Outstanding is what the farmer
        is owed today: everything they have earned, less every payment recorded here.
      </p>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Farmer</th>
              <th>Mobile</th>
              <th>Earned</th>
              <th>Already paid</th>
              <th>Outstanding</th>
              <th aria-label="Actions"></th>
            </tr>
          </thead>
          <tbody>
            {list.map((r) => (
              <tr key={r.seller}>
                <td data-label="Farmer"><strong>{r.seller_name || `#${r.seller}`}</strong></td>
                <td data-label="Mobile">{r.seller_phone}</td>
                <td data-label="Earned">{money(r.total_earned)}</td>
                <td data-label="Already paid">{money(r.total_paid)}</td>
                <td data-label="Outstanding">
                  <strong>{money(r.outstanding)}</strong>
                  {Number(r.outstanding) < 0 && (
                    <div className="muted small">Overpaid. Please check.</div>
                  )}
                </td>
                <td className="row-actions">
                  {Number(r.outstanding) > 0 && (
                    <button className="btn btn-primary btn-sm" onClick={() => setPaying(r)}>
                      Record payment
                    </button>
                  )}
                  <button className="btn btn-ghost btn-sm" onClick={() => setHistory(r)}>
                    Payments
                  </button>
                </td>
              </tr>
            ))}
            {list.length === 0 && (
              <tr><td colSpan={6} className="empty">No farmer has earned anything yet.</td></tr>
            )}
          </tbody>
          {list.length > 0 && (
            <tfoot>
              <tr>
                <td colSpan={4}><strong>Still to pay out</strong></td>
                <td colSpan={2}><strong>{money(outstanding)}</strong></td>
              </tr>
            </tfoot>
          )}
        </table>
      </div>

      {paying && (
        <RecordPaymentModal
          row={paying}
          onClose={() => setPaying(null)}
          onDone={() => {
            setNotice('')
            onRefresh()
          }}
        />
      )}
      {history && (
        <PaymentHistoryModal
          row={history}
          onClose={() => setHistory(null)}
          onDone={(filed) => {
            setNotice(filed ?? '')
            onRefresh()
          }}
        />
      )}
    </>
  )
}

function RecordPaymentModal({
  row,
  onClose,
  onDone,
}: {
  row: PayoutRow
  onClose: () => void
  onDone: () => void
}) {
  const owed = Number(row.outstanding)
  const [amount, setAmount] = useState(owed.toFixed(2))
  const [paidOn, setPaidOn] = useState(new Date().toISOString().slice(0, 10))
  const [method, setMethod] = useState<PayoutMethod>('cash')
  const [reference, setReference] = useState('')
  const [note, setNote] = useState('')

  const save = useMutation({
    mutationFn: () =>
      api('/api/ledger/payouts/', {
        method: 'POST',
        body: {
          seller: row.seller,
          amount,
          paid_on: paidOn,
          method,
          reference: reference.trim(),
          note: note.trim(),
        },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''
  const entered = Number(amount) || 0

  return (
    <Modal title={`Record a payment to ${row.seller_name || row.seller_phone}`} onClose={onClose}>
      <p className="muted">
        Write this down only once the farmer has actually been paid. It is a record of what
        happened, not an instruction to pay: nothing here moves any money.
      </p>
      <p className="muted">They are owed {money(row.outstanding)} at the moment.</p>

      <label className="field">
        <span>Amount paid (₹)</span>
        <input
          className="input"
          type="number"
          min="0"
          step="0.01"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          autoFocus
        />
      </label>

      <label className="field">
        <span>Paid on</span>
        <input
          className="input"
          type="date"
          value={paidOn}
          max={new Date().toISOString().slice(0, 10)}
          onChange={(e) => setPaidOn(e.target.value)}
        />
      </label>

      <label className="field">
        <span>How it was paid</span>
        <select
          className="input"
          value={method}
          onChange={(e) => setMethod(e.target.value as PayoutMethod)}
        >
          <option value="cash">Cash</option>
          <option value="upi">UPI</option>
          <option value="bank">Bank transfer</option>
        </select>
      </label>

      <label className="field">
        <span>Reference (optional)</span>
        <input
          className="input"
          placeholder="e.g. UPI reference or voucher number"
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
      </label>

      <label className="field">
        <span>Note (optional)</span>
        <input className="input" value={note} onChange={(e) => setNote(e.target.value)} />
      </label>

      {entered > 0 && entered < owed && (
        <p className="notice">
          A part payment. {money((owed - entered).toFixed(2))} stays outstanding.
        </p>
      )}
      {entered > owed && (
        <p className="void-warning">
          That is more than they are owed. Only record it if the money really was handed over.
        </p>
      )}

      <p className="muted">
        A payment record cannot be edited afterwards. A mistake is cancelled instead, and only the
        Primary Controller can allow that.
      </p>

      {errorMsg && <div className="login-error">{errorMsg}</div>}

      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
        <button
          className="btn btn-primary"
          onClick={() => save.mutate()}
          disabled={save.isPending || entered <= 0}
        >
          Record the payment
        </button>
      </div>
    </Modal>
  )
}

function PaymentHistoryModal({
  row,
  onClose,
  onDone,
}: {
  row: PayoutRow
  onClose: () => void
  onDone: (filed: string | null) => void
}) {
  const [cancelling, setCancelling] = useState<Payout | null>(null)
  const [reason, setReason] = useState('')

  const payments = useQuery({
    queryKey: ['payouts', 'list', row.seller],
    queryFn: () => apiList<Payout>(`/api/ledger/payouts/?seller=${row.seller}`),
  })

  const cancel = useMutation({
    mutationFn: (p: Payout) =>
      api(`/api/ledger/payouts/${p.id}/cancel/`, {
        method: 'POST',
        body: { reason: reason.trim() },
      }),
    onSuccess: (result) => {
      setCancelling(null)
      setReason('')
      payments.refetch()
      onDone(filedForApproval(result))
    },
  })
  const errorMsg = cancel.error instanceof ApiError ? cancel.error.message : ''
  const list = payments.data ?? []

  return (
    <Modal title={`Payments to ${row.seller_name || row.seller_phone}`} onClose={onClose}>
      {payments.isLoading && <p className="muted">Loading…</p>}
      {!payments.isLoading && list.length === 0 && (
        <p className="muted">Nothing has been paid to this farmer yet.</p>
      )}

      {list.map((p) => (
        <div key={p.id} className="payout-row">
          <div>
            <strong>{money(p.amount)}</strong>{' '}
            <span className="muted">
              {p.method_display} on {p.paid_on}
            </span>
            <div className="muted small">
              recorded by {p.recorded_by_name}
              {p.reference ? `, ref ${p.reference}` : ''}
            </div>
            {p.note && <div className="muted small">{p.note}</div>}
            {p.is_cancelled && (
              <div className="payout-cancelled">Cancelled: {p.cancel_reason}</div>
            )}
          </div>
          {!p.is_cancelled && (
            <button className="btn btn-ghost btn-sm" onClick={() => setCancelling(p)}>
              Cancel record
            </button>
          )}
        </div>
      ))}

      {cancelling && (
        <>
          <p className="void-warning" style={{ marginTop: '1rem' }}>
            Cancelling the record of {money(cancelling.amount)} paid on {cancelling.paid_on} puts
            that amount back on what this farmer is owed. Only do this if the payment was written
            down in error. Only the Primary Controller can allow it.
          </p>
          <label className="field">
            <span>Why is this record wrong?</span>
            <input
              className="input"
              placeholder="e.g. Entered twice by mistake"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              autoFocus
            />
          </label>
          {errorMsg && <div className="login-error">{errorMsg}</div>}
          <div className="modal-actions">
            <button className="btn btn-ghost" onClick={() => setCancelling(null)}>
              Keep the record
            </button>
            <button
              className="btn btn-danger"
              onClick={() => cancel.mutate(cancelling)}
              disabled={cancel.isPending || reason.trim().length === 0}
            >
              Cancel this record
            </button>
          </div>
        </>
      )}

      {!cancelling && (
        <div className="modal-actions">
          <button className="btn btn-primary" onClick={onClose}>
            Done
          </button>
        </div>
      )}
    </Modal>
  )
}

interface ChangeRatioProps {
  current: CommissionRatio
  onClose: () => void
  onDone: () => void
}

function ChangeRatioModal({ current, onClose, onDone }: ChangeRatioProps) {
  const [step, setStep] = useState<'edit' | 'confirm'>('edit')
  const [dept, setDept] = useState(String(current.department_pct))

  const deptNum = Number(dept)
  const farmerNum = 100 - deptNum
  const valid = Number.isInteger(deptNum) && deptNum >= 0 && deptNum <= 100
  const unchanged = deptNum === current.department_pct

  const mutation = useMutation({
    mutationFn: () =>
      api('/api/ledger/commission-ratios/', {
        method: 'POST',
        body: { department_pct: deptNum, farmer_pct: farmerNum },
      }),
    onSuccess: () => {
      onDone()
      onClose()
    },
  })
  const errorMsg = mutation.error instanceof ApiError ? mutation.error.message : ''

  if (step === 'edit') {
    return (
      <Modal title="Change commission split" onClose={onClose}>
        <p className="muted">
          Set the department's percentage. The farmer's share is the remainder. This is the cut
          the department keeps on every farmer sale.
        </p>
        <label className="field">
          <span>Department share (%)</span>
          <input
            className="input"
            type="number"
            min="0"
            max="100"
            value={dept}
            onChange={(e) => setDept(e.target.value)}
            autoFocus
          />
        </label>
        <div className="ratio-preview">
          <span>
            Department <strong>{valid ? deptNum : '-'}%</strong>
          </span>
          <span>
            Farmer <strong>{valid ? farmerNum : '-'}%</strong>
          </span>
        </div>
        <div className="modal-actions">
          <button className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn btn-primary"
            onClick={() => setStep('confirm')}
            disabled={!valid || unchanged}
          >
            Continue
          </button>
        </div>
      </Modal>
    )
  }

  return (
    <Modal title="Confirm the new split" onClose={onClose}>
      <div className="ratio-warning">
        <strong>Please read before confirming.</strong>
        <ul>
          <li>
            All <strong>future</strong> orders will use {deptNum}% department / {farmerNum}% farmer.
          </li>
          <li>
            <strong>Past orders are not affected</strong> and keep the split they were placed under.
          </li>
          <li>This takes effect immediately and is recorded against your account.</li>
        </ul>
      </div>
      {errorMsg && <div className="login-error">{errorMsg}</div>}
      <div className="modal-actions">
        <button className="btn btn-ghost" onClick={() => setStep('edit')}>
          Back
        </button>
        <button
          className="btn btn-danger"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
        >
          Confirm change to {deptNum}% / {farmerNum}%
        </button>
      </div>
    </Modal>
  )
}

function Total({ label, value, accent }: { label: string; value: string; accent?: boolean }) {
  return (
    <div className={`total-card${accent ? ' is-accent' : ''}`}>
      <span className="total-label">{label}</span>
      <span className="total-value">{value}</span>
    </div>
  )
}

interface DepartmentUpiData {
  vpa: string
  payee_name: string
}

function DepartmentUpiCard() {
  const qc = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [vpa, setVpa] = useState('')
  const [payeeName, setPayeeName] = useState('')

  const upi = useQuery({
    queryKey: ['department-upi'],
    queryFn: () => api<DepartmentUpiData>('/api/orders/department-upi/'),
  })

  const save = useMutation({
    mutationFn: () =>
      api('/api/orders/department-upi/', {
        method: 'PUT',
        body: { vpa: vpa.trim(), payee_name: payeeName.trim() },
      }),
    onSuccess: () => {
      setEditing(false)
      qc.invalidateQueries({ queryKey: ['department-upi'] })
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''

  function startEdit() {
    setVpa(upi.data?.vpa ?? '')
    setPayeeName(upi.data?.payee_name ?? '')
    setEditing(true)
  }

  return (
    <div className="card" style={{ padding: '1rem', marginBottom: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
        <div>
          <strong>Department UPI</strong>
          <div className="muted small">
            Shown as the payment QR at COD-UPI deliveries. All money is collected by the
            department; farmer shares are settled from the ledger.
          </div>
          {!editing && (
            <div style={{ marginTop: '0.4rem' }}>
              {upi.data?.vpa
                ? <>UPI ID: <strong>{upi.data.vpa}</strong>{upi.data.payee_name && <span className="muted"> · {upi.data.payee_name}</span>}</>
                : <span className="muted">Not set yet. Deliverers cannot show a UPI QR until this is set.</span>}
            </div>
          )}
        </div>
        {!editing && (
          <button className="btn btn-ghost btn-sm" onClick={startEdit}>
            {upi.data?.vpa ? 'Edit' : 'Set UPI ID'}
          </button>
        )}
      </div>

      {editing && (
        <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'flex-end', marginTop: '0.75rem' }}>
          <label className="field" style={{ flex: '1 1 220px' }}>
            <span>UPI ID (VPA)</span>
            <input className="input" placeholder="office@sbi" value={vpa}
              onChange={(e) => setVpa(e.target.value)} />
          </label>
          <label className="field" style={{ flex: '1 1 220px' }}>
            <span>Payee name</span>
            <input className="input" placeholder="Makkaraparamba Agri Office" value={payeeName}
              onChange={(e) => setPayeeName(e.target.value)} />
          </label>
          <button className="btn btn-primary" onClick={() => save.mutate()}
            disabled={save.isPending || !vpa.trim()}>
            Save
          </button>
          <button className="btn btn-ghost" onClick={() => setEditing(false)}>
            Cancel
          </button>
          {errorMsg && <div className="login-error" style={{ flexBasis: '100%' }}>{errorMsg}</div>}
        </div>
      )}
    </div>
  )
}
