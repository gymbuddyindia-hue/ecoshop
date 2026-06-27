import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { InventoryRow } from '../lib/types'

export function Inventory() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['inventory'],
    queryFn: () => api<InventoryRow[]>('/api/listings/inventory/'),
  })

  if (isLoading) return <div className="page-state">Loading inventory…</div>
  if (error) return <div className="page-state error">Could not load inventory.</div>

  const rows = data ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Inventory</h1>
          <p className="muted">Live stock summed across all sellers, by catalogue item.</p>
        </div>
      </header>

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Total live stock</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.catalogue_item}>
                <td>
                  <strong>{r.item_name}</strong>
                </td>
                <td>{r.total_stock}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={2} className="empty">
                  No live stock yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
