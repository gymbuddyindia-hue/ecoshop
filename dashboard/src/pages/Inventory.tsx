import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError, downloadFile } from '../lib/api'
import type { InventoryItem } from '../lib/types'
import './inventory.css'

function num(value: number | string | null): number | null {
  if (value === null || value === '') return null
  const n = Number(value)
  return Number.isNaN(n) ? null : n
}

function money(value: number | string | null): string {
  const n = num(value)
  return n === null ? '-' : `₹${n.toFixed(2)}`
}

function qty(value: number | string): string {
  const n = num(value)
  return n === null ? '-' : String(n)
}

/** The file name the office ends up with: dated, so a folder of them sorts. */
function excelFilename(): string {
  const today = new Date()
  const stamp = [
    today.getFullYear(),
    String(today.getMonth() + 1).padStart(2, '0'),
    String(today.getDate()).padStart(2, '0'),
  ].join('-')
  return `eco-shop-inventory-${stamp}.xlsx`
}

export function Inventory() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['inventory'],
    queryFn: () => api<InventoryItem[]>('/api/listings/inventory/'),
  })
  const [search, setSearch] = useState('')
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')

  async function downloadExcel() {
    setDownloadError('')
    setDownloading(true)
    try {
      await downloadFile('/api/listings/inventory-excel/', excelFilename())
    } catch (e) {
      setDownloadError(
        e instanceof ApiError
          ? e.message
          : 'Could not build the Excel file. Please try again.',
      )
    } finally {
      setDownloading(false)
    }
  }

  const items = useMemo(() => {
    const all = data ?? []
    const q = search.trim().toLowerCase()
    if (!q) return all
    return all.filter((item) => {
      const haystack = [
        item.item_name,
        item.item_name_ml,
        item.section,
        ...item.sellers.map((s) => s.seller_name),
      ]
        .join(' ')
        .toLowerCase()
      return haystack.includes(q)
    })
  }, [data, search])

  if (isLoading) return <div className="page-state">Loading inventory…</div>
  if (error) return <div className="page-state error">Could not load inventory.</div>

  const total = data?.length ?? 0

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Inventory</h1>
          <p className="muted">
            Live stock by item: who is selling it, in what unit, and the prices it lists and
            sells at.
          </p>
        </div>
        <div className="inv-page-actions">
          <button
            className="btn btn-primary"
            onClick={downloadExcel}
            disabled={downloading || total === 0}
            title="Save the whole inventory as an Excel file"
          >
            {downloading ? 'Preparing…' : '⬇ Download Excel'}
          </button>
          <p className="muted small">
            The whole list, not just what the search shows.
          </p>
        </div>
      </header>

      {downloadError && <div className="login-error">{downloadError}</div>}

      <div className="inv-search">
        <span className="inv-search-icon" aria-hidden>
          🔍
        </span>
        <input
          className="input"
          type="search"
          placeholder="Search by item or farmer name…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search inventory"
        />
        {search && (
          <span className="inv-search-count muted">
            {items.length} of {total}
          </span>
        )}
      </div>

      {items.length === 0 && (
        <div className="card">
          <div className="empty" style={{ padding: '2.5rem' }}>
            {total === 0 ? 'No live stock yet.' : 'No items match your search.'}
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
