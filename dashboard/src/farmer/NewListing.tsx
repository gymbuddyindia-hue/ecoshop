import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList, ApiError } from '../lib/api'
import type { CatalogueItem, PriceHint, Section } from '../lib/types'

function money(v: number | string | null): string | null {
  if (v === null || v === undefined || v === '') return null
  const n = Number(v)
  return Number.isNaN(n) ? null : `₹${n.toFixed(2)}`
}

export function NewListing() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [itemId, setItemId] = useState<number | ''>('')
  const [price, setPrice] = useState('')
  const [stock, setStock] = useState('')
  const [description, setDescription] = useState('')

  const sections = useQuery({
    queryKey: ['sections'],
    queryFn: () => apiList<Section>('/api/catalogue/sections/'),
  })
  const items = useQuery({
    queryKey: ['items'],
    queryFn: () => apiList<CatalogueItem>('/api/catalogue/items/'),
  })

  // Farmers may only list in farmer-allowed sections.
  const allowed = useMemo(() => {
    const ok = new Set((sections.data ?? []).filter((s) => s.farmer_allowed).map((s) => s.id))
    return (items.data ?? []).filter((it) => ok.has(it.section))
  }, [sections.data, items.data])

  const selected = allowed.find((it) => it.id === itemId)
  const unit = selected?.default_unit_name ?? 'unit'

  const hint = useQuery({
    queryKey: ['price-hint', itemId],
    queryFn: () => api<PriceHint>(`/api/listings/price-hint/?catalogue_item=${itemId}`),
    enabled: itemId !== '',
  })

  const create = useMutation({
    mutationFn: () =>
      api('/api/listings/', {
        method: 'POST',
        body: {
          catalogue_item: itemId,
          unit: selected?.default_unit,
          proposed_price: price.trim(),
          stock_qty: stock.trim(),
          description: description.trim(),
        },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-listings'] })
      nav('/my-listings')
    },
  })
  const errorMsg = create.error instanceof ApiError ? create.error.message : ''

  const suggested = money(hint.data?.suggested_price ?? null)

  return (
    <div className="shop">
      <header className="shop-header">
        <button className="back" onClick={() => nav('/my-listings')} aria-label="Back">
          ‹
        </button>
        <div className="brand-line">
          <strong>List produce</strong>
        </div>
        <span style={{ width: 34 }} />
      </header>

      <main className="shop-body">
        <p className="notice">
          A controller reviews your listing and sets the final price before it goes live.
        </p>

        <label className="field">
          <span>Item</span>
          <select className="input" value={itemId} onChange={(e) => setItemId(Number(e.target.value))}>
            <option value="">Choose an item…</option>
            {allowed.map((it) => (
              <option key={it.id} value={it.id}>
                {it.name_en} (sold in {it.default_unit_name})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          <span>Proposed price (₹ per {unit})</span>
          <input className="input" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} />
        </label>

        {suggested && (
          <p className="notice" style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <span>Suggested price {suggested}</span>
            <button
              className="btn btn-sm btn-ghost"
              onClick={() => setPrice(String(Number(hint.data!.suggested_price).toFixed(2)))}
            >
              Use
            </button>
            {money(hint.data?.market_avg_price ?? null) && (
              <span className="muted">Others: {money(hint.data?.market_avg_price ?? null)}</span>
            )}
          </p>
        )}

        <label className="field">
          <span>Stock quantity (in {unit})</span>
          <input className="input" inputMode="decimal" value={stock} onChange={(e) => setStock(e.target.value)} />
        </label>

        <label className="field">
          <span>Description (optional)</span>
          <textarea
            className="input"
            rows={2}
            placeholder="How it is packed or delivered (bottle, jug, bunch), variety, freshness…"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>

        {errorMsg && <p className="error-text">{errorMsg}</p>}

        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.85rem' }}
          disabled={create.isPending || !itemId || !price.trim() || !stock.trim()}
          onClick={() => create.mutate()}
        >
          {create.isPending ? 'Submitting…' : 'Submit for approval'}
        </button>
      </main>
    </div>
  )
}
