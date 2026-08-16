import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api, ApiError, apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useConfirm } from '../components/Confirm'
import { SearchField, matchesSearch } from '../components/SearchField'
import type { CustomerOrder } from '../lib/types'

function paymentLabel(mode: string): string {
  if (mode === 'prepaid') return 'Prepaid'
  if (mode === 'cod_upi') return 'UPI at delivery'
  if (mode === 'cod_cash') return 'Cash on delivery'
  return mode
}

/**
 * Whether the customer can still call this off themselves.
 *
 * Only while the office has not approved it, which is exactly while no seller
 * knows it exists. After that a farmer may already have picked the produce, so
 * it becomes a phone call and the office's decision.
 */
function canCancel(order: CustomerOrder): boolean {
  if (order.is_void) return false
  return order.fulfilments.every((f) => f.delivery_status === 'awaiting_approval')
}

export function Orders() {
  const { user } = useAuth()
  const nav = useNavigate()
  const qc = useQueryClient()
  const confirm = useConfirm()
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  // Farmers see this same screen as their purchases, so it needs a way back to
  // the produce they owe someone. A customer has no second list and sees none
  // of this.
  const isFarmer = user?.role === 'farmer'
  const { data, isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => apiList<CustomerOrder>('/api/orders/'),
  })

  const cancel = useMutation({
    mutationFn: (order: CustomerOrder) =>
      api(`/api/orders/${order.id}/cancel/`, { method: 'POST' }),
    onSuccess: () => {
      setError('')
      qc.invalidateQueries({ queryKey: ['orders'] })
      // The produce goes back on sale, so the shop is now out of date.
      qc.invalidateQueries({ queryKey: ['listings'] })
    },
    onError: (e) =>
      setError(e instanceof ApiError ? e.message : 'Could not cancel that order.'),
  })

  // Searched by what was bought, not by order number: nobody remembers that
  // the beans were order 41, but they do remember the beans.
  const orders = data ?? []
  const shown = useMemo(
    () =>
      orders.filter((order) =>
        matchesSearch(
          order.fulfilments.flatMap((f) => f.items.map((it) => it.item_name)),
          search,
        ),
      ),
    [orders, search],
  )

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>{isFarmer ? 'Things I bought' : 'My orders'}</strong>
        </div>
      </header>

      {isFarmer && (
        <div className="seg">
          <button className="seg-btn" onClick={() => nav('/my-orders')}>
            To deliver
          </button>
          <button className="seg-btn is-active" aria-current="page">
            Things I bought
          </button>
        </div>
      )}

      <main className="shop-body">
        {orders.length > 3 && (
          <SearchField
            value={search}
            onChange={setSearch}
            placeholder="Search by what you bought"
            label="Search your orders by item"
            showing={shown.length}
            total={orders.length}
          />
        )}
        {error && <p className="error-text">{error}</p>}
        {isLoading && <p className="empty-state">Loading…</p>}
        {data && data.length === 0 && (
          <p className="empty-state">
            {isFarmer
              ? 'You have not bought anything yet. This is not your delivery list; that is under To deliver.'
              : 'No orders yet. Your purchases will appear here.'}
          </p>
        )}
        {orders.length > 0 && shown.length === 0 && (
          <p className="empty-state">No order has “{search.trim()}” in it.</p>
        )}
        {shown.map((order) => (
          <div className="order-card" key={order.id}>
            <div className="head">
              <span>Order #{order.id}</span>
              <span>₹{order.total}</span>
            </div>
            <div className="muted" style={{ fontSize: 'var(--text-sm)' }}>
              {paymentLabel(order.payment_mode)} · {order.payment_status.replace(/_/g, ' ')}
            </div>
            {/* Grouped by seller, because each seller delivers their own part
                and is charged for their own trip. One flat "delivery" line
                would leave a customer with two farmers wondering where the
                figure came from. */}
            <div style={{ marginTop: '0.5rem' }}>
              {order.fulfilments.map((f) => (
                <div key={f.id} className="order-seller">
                  {f.items.map((it) => (
                    <div key={it.id}>
                      {it.qty} {it.unit_name} {it.item_name}
                    </div>
                  ))}
                  <div className="method-line">{f.method_display}</div>

                  {/* Where to go, for produce being collected from a farm. Only
                      appears once the office has approved the order, which is
                      the first moment the farmer knows about it either. */}
                  {f.collect_from && (
                    <div className="collect-from">
                      <strong>Collect from {f.collect_from.name}</strong>
                      <div>{f.collect_from.address}</div>
                      <div>{f.collect_from.pincode}</div>
                      <a href={`tel:${f.collect_from.phone}`}>{f.collect_from.phone}</a>
                    </div>
                  )}
                  {Number(f.delivery_charge) > 0 ? (
                    <div className="muted small">
                      Delivery from {f.seller_name || 'the seller'}: ₹{f.delivery_charge}
                      {f.distance_km ? ` (about ${f.distance_km} km away)` : ''}
                    </div>
                  ) : (
                    <div className="muted small">
                      Delivery from {f.seller_name || 'the seller'}: free
                      {f.distance_km ? ` (about ${f.distance_km} km away)` : ''}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <div className="muted small" style={{ marginTop: '0.5rem' }}>
              Items ₹{order.items_total}
              {Number(order.delivery_charge) > 0
                ? ` · Delivery ₹${order.delivery_charge}`
                : ' · Delivery free'}
            </div>

            {order.is_void && (
              <div className="muted small" style={{ marginTop: '0.4rem' }}>
                Cancelled. {order.void_reason}
              </div>
            )}

            {canCancel(order) && (
              <button
                className="btn btn-ghost btn-sm"
                style={{ marginTop: '0.6rem' }}
                onClick={() =>
                  confirm({
                    title: `Cancel order #${order.id}?`,
                    body: (
                      <>
                        <p>
                          The office has not sent this to the seller yet, so nothing has been
                          picked or packed. Cancelling now costs nobody anything and puts the
                          produce back on sale.
                        </p>
                        <p>You cannot undo this. Order again if you change your mind.</p>
                      </>
                    ),
                    confirmLabel: 'Cancel my order',
                    tone: 'danger',
                    onConfirm: () => cancel.mutate(order),
                  })
                }
                disabled={cancel.isPending}
              >
                Cancel this order
              </button>
            )}
            {!order.is_void && !canCancel(order) && (
              <div className="muted small" style={{ marginTop: '0.4rem' }}>
                The seller has been told about this order. To change it, please ring the office.
              </div>
            )}
          </div>
        ))}
      </main>
    </div>
  )
}
