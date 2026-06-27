import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { InventoryItem } from '../lib/types'
import './inventory.css'

function num(value: number | string | null): number | null {
  if (value === null || value === '') return null
  const n = Number(value)
  return Number.isNaN(n) ? null : n
}

function money(value: number | string | null): string {
  const n = num(value)
  return n === null ? '—' : `₹${n.toFixed(2)}`
}

function qty(value: number | string): string {
  const n = num(value)
  return n === null ? '—' : String(n)
}

export function Inventory() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['inventory'],
    queryFn: () => api<InventoryItem[]>('/api/listings/inventory/'),
  })

  if (isLoading) return <div className="page-state">Loading inventory…</div>
  if (error) return <div className="page-state error">Could not load inventory.</div>

  const items = data ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Inventory</h1>
          <p className="muted">
            Live stock by item — who's selling it, in what unit, and the prices it lists and
            sells at.
          </p>
        </div>
      </header>

      {items.length === 0 && (
        <div className="card">
          <div className="empty" style={{ padding: '2.5rem' }}>
            No live stock yet.
          </div>
        </div>
      )}

      <div className="inv-grid">
        {items.map((item) => (
          <article key={item.catalogue_item} className="card inv-card">
            <div className="inv-head">
              <div>
                <h2 className="inv-title">{item.item_name}</h2>
                <span className="muted small ml">{item.item_name_ml}</span>
              </div>
              <span className="inv-section">{item.section.replace(/-/g, ' ')}</span>
            </div>

            <div className="inv-stats">
              <Stat label="Total stock" value={`${qty(item.total_stock)} ${item.unit_name}`} strong />
              <Stat label="Sellers" value={String(item.seller_count)} />
              <Stat label="Avg listed" value={money(item.avg_listed_price)} />
              <Stat label="Avg sold at" value={money(item.avg_sold_price)} accent />
            </div>

            <table className="table inv-sellers">
              <thead>
                <tr>
                  <th>Farmer</th>
                  <th>Stock</th>
                  <th>Price</th>
                </tr>
              </thead>
              <tbody>
                {item.sellers.map((s) => (
                  <tr key={s.listing_id}>
                    <td>
                      {s.seller_name}
                      {s.is_department && <span className="tag-dept">Dept</span>}
                    </td>
                    <td>
                      {qty(s.stock_qty)} {s.unit_name}
                    </td>
                    <td>{money(s.price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </article>
        ))}
      </div>
    </div>
  )
}

interface StatProps {
  label: string
  value: string
  strong?: boolean
  accent?: boolean
}

function Stat({ label, value, strong, accent }: StatProps) {
  return (
    <div className={`inv-stat${accent ? ' is-accent' : ''}`}>
      <span className="inv-stat-label">{label}</span>
      <span className={`inv-stat-value${strong ? ' is-strong' : ''}`}>{value}</span>
    </div>
  )
}
