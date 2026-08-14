import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import type { CustomerOrder } from '../lib/types'

function paymentLabel(mode: string): string {
  if (mode === 'prepaid') return 'Prepaid'
  if (mode === 'cod_upi') return 'UPI at delivery'
  if (mode === 'cod_cash') return 'Cash on delivery'
  return mode
}

export function Orders() {
  const { data, isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => apiList<CustomerOrder>('/api/orders/'),
  })

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>My orders</strong>
        </div>
      </header>

      <main className="shop-body">
        {isLoading && <p className="empty-state">Loading…</p>}
        {data && data.length === 0 && (
          <p className="empty-state">No orders yet. Your purchases will appear here.</p>
        )}
        {(data ?? []).map((order) => (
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
          </div>
        ))}
      </main>
    </div>
  )
}
