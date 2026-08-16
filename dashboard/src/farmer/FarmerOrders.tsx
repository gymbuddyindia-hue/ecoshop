import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import { UpiQr } from './UpiQr'
import { NewOrderFlash, NotificationBell } from '../components/NotificationBell'
import { SignOutButton } from '../components/SignOutButton'
import { SearchField, matchesSearch } from '../components/SearchField'
import type { DepartmentUpi, FarmerFulfilment } from '../lib/types'

/**
 * The next thing this seller can do, which depends on the journey.
 *
 * A delivery is started and then completed. A collection is set aside, marked
 * ready so the customer knows it is worth coming for, and then handed over.
 * Offering "Start delivery" on produce somebody is coming to fetch would have
 * the seller telling the customer the wrong story.
 */
function nextStep(
  status: string,
  isCollection: boolean,
): { label: string; to: string } | null {
  if (isCollection) {
    if (status === 'pending' || status === 'assigned') {
      return { label: 'Ready to collect', to: 'ready_to_collect' }
    }
    if (status === 'ready_to_collect') {
      return { label: 'Handed over', to: 'delivered' }
    }
    return null
  }
  if (status === 'pending' || status === 'assigned') {
    return { label: 'Start delivery', to: 'out_for_delivery' }
  }
  if (status === 'out_for_delivery') return { label: 'Mark delivered', to: 'delivered' }
  return null
}

function paymentLabel(mode: string): string {
  if (mode === 'prepaid') return 'Prepaid'
  if (mode === 'cod_upi') return 'COD, UPI at delivery (department UPI)'
  if (mode === 'cod_cash') return 'COD, cash at delivery'
  return mode
}

export function FarmerOrders() {
  const { user } = useAuth()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [qrFor, setQrFor] = useState<FarmerFulfilment | null>(null)
  const [upi, setUpi] = useState<DepartmentUpi | null>(null)
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')

  const { data, isLoading, error } = useQuery({
    queryKey: ['fulfilments'],
    queryFn: () => apiList<FarmerFulfilment>('/api/orders/fulfilments/'),
  })

  const advance = useMutation({
    mutationFn: (v: { id: number; status: string }) =>
      api(`/api/orders/fulfilments/${v.id}/`, { method: 'PATCH', body: { delivery_status: v.status } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['fulfilments'] }),
  })

  async function showQr(f: FarmerFulfilment) {
    setNotice('')
    const dept = upi ?? (await api<DepartmentUpi>('/api/orders/department-upi/').catch(() => null))
    if (!dept || !dept.vpa) {
      setNotice('The department UPI is not set up yet. Please ask the office.')
      return
    }
    setUpi(dept)
    setQrFor(f)
  }

  // Searched by produce, because that is what a farmer is holding when they
  // come looking: they know they have beans to deliver, not order 41.
  const jobs = data ?? []
  const shown = useMemo(
    () => jobs.filter((f) => matchesSearch(f.items.map((it) => it.item_name), search)),
    [jobs, search],
  )

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>To deliver</strong>
          <span>{user?.name || 'Farmer'}</span>
        </div>
        <div className="header-actions">
          <NotificationBell orderHref="/my-orders" onOpenOrder={nav} />
          <SignOutButton />
        </div>
      </header>
      <NewOrderFlash />

      {/* A farmer has two lists that could both be called "orders". Naming them
          and linking across means neither has to be opened to work out which
          one it is. */}
      <div className="seg">
        <button className="seg-btn is-active" aria-current="page">
          To deliver
        </button>
        <button className="seg-btn" onClick={() => nav('/orders')}>
          Things I bought
        </button>
      </div>

      <main className="shop-body">
        {jobs.length > 3 && (
          <SearchField
            value={search}
            onChange={setSearch}
            placeholder="Search by produce"
            label="Search your deliveries by item"
            showing={shown.length}
            total={jobs.length}
          />
        )}
        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load orders.</p>}
        {data && data.length === 0 && (
          <p className="empty-state">
            No orders yet. When a customer buys your produce it appears here with delivery details.
          </p>
        )}
        {notice && <p className="notice">{notice}</p>}

        {jobs.length > 0 && shown.length === 0 && (
          <p className="empty-state">No delivery has “{search.trim()}” in it.</p>
        )}
        {shown.map((f) => {
          const step = nextStep(f.delivery_status, f.is_collection)
          return (
            <div className="order-card" key={f.id}>
              <div className="head">
                <span>Order #{f.order}</span>
                <span className={`pill pill-${f.delivery_status === 'delivered' ? 'live' : 'pending'}`}>
                  {f.delivery_status.replace(/_/g, ' ')}
                </span>
              </div>

              <div className="method-line">
                {f.is_collection ? '🧺' : '🚚'} {f.method_display}
                {f.is_collection && (
                  <span className="muted small">
                    {' '}
                    Keep it aside. Mark it ready when it is, and hand it over when they come.
                  </span>
                )}
              </div>

              <div style={{ margin: '0.4rem 0' }}>
                {f.items.map((it) => (
                  <div key={it.id}>
                    {it.qty} {it.unit_name} {it.item_name}: ₹{it.line_total}
                  </div>
                ))}
              </div>

              <div className="muted" style={{ fontSize: 'var(--text-sm)' }}>
                Deliver to <strong>{f.customer_name || 'Customer'}</strong> · {f.customer_phone}
                {f.delivery_address && (
                  <div>{f.delivery_address.line}, {f.delivery_address.pincode}</div>
                )}
              </div>
              <div className="muted" style={{ fontSize: 'var(--text-sm)', marginTop: '0.2rem' }}>
                {paymentLabel(f.payment_mode)} ({f.payment_status.replace(/_/g, ' ')})
              </div>

              {f.payment_mode === 'cod_upi' && f.payment_status === 'pending' && (
                <button
                  className="btn btn-ghost"
                  style={{ width: '100%', justifyContent: 'center', marginTop: '0.5rem' }}
                  onClick={() => showQr(f)}
                >
                  Show department UPI QR
                </button>
              )}

              {step && (
                <button
                  className="btn btn-primary"
                  style={{ width: '100%', justifyContent: 'center', marginTop: '0.5rem' }}
                  disabled={advance.isPending}
                  onClick={() => advance.mutate({ id: f.id, status: step.to })}
                >
                  {step.label}
                </button>
              )}
            </div>
          )
        })}
      </main>

      {qrFor && upi && (
        <UpiQr
          upi={upi}
          amount={qrFor.items.reduce((s, it) => s + (Number(it.line_total) || 0), 0).toFixed(2)}
          orderId={qrFor.order}
          onClose={() => setQrFor(null)}
        />
      )}
    </div>
  )
}
