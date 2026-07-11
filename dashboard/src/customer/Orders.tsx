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
            <div style={{ marginTop: '0.5rem' }}>
              {order.fulfilments.flatMap((f) =>
                f.items.map((it) => (
                  <div key={it.id}>
                    {it.qty} {it.unit_name} {it.item_name}
                  </div>
                )),
              )}
            </div>
          </div>
        ))}
      </main>
    </div>
  )
}
