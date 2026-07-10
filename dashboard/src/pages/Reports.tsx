import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, apiList, tokenStore } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Modal } from '../components/Modal'
import type { CommissionRatio, LedgerReport, PayoutRow, Section } from '../lib/types'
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
        <PayoutView rows={payouts.data} loading={payouts.isLoading} />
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
                <td>{new Date(e.timestamp).toLocaleDateString('en-IN')}</td>
                <td><strong>{e.item_name}</strong></td>
                <td>{e.seller_name || `#${e.seller}`}</td>
                <td>{money(e.gross_amount)}</td>
                <td>{money(e.department_share)}</td>
                <td>{money(e.farmer_share)}</td>
                <td className="small">{e.payment_mode}</td>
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

function PayoutView({ rows, loading }: { rows?: PayoutRow[]; loading: boolean }) {
  if (loading) return <div className="page-state">Loading payouts…</div>
  const list = rows ?? []
  const total = list.reduce((sum, r) => sum + Number(r.total_owed), 0)

  return (
    <div className="card">
      <table className="table">
        <thead>
          <tr>
            <th>Farmer</th>
            <th>Mobile</th>
            <th>Owed for this period</th>
          </tr>
        </thead>
        <tbody>
          {list.map((r) => (
            <tr key={r.seller}>
              <td><strong>{r.seller_name || `#${r.seller}`}</strong></td>
              <td>{r.seller_phone}</td>
              <td>{money(r.total_owed)}</td>
            </tr>
          ))}
          {list.length === 0 && (
            <tr><td colSpan={3} className="empty">No farmer payouts for these filters.</td></tr>
          )}
        </tbody>
        {list.length > 0 && (
          <tfoot>
            <tr>
              <td colSpan={2}><strong>Total to pay out</strong></td>
              <td><strong>{money(total)}</strong></td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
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
                : <span className="muted">Not set yet — deliverers cannot show a UPI QR until this is set.</span>}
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
