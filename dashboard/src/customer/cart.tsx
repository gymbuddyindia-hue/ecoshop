import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { DeliveryMethod, Listing } from '../lib/types'

export interface CartLine {
  listing: Listing
  qty: number
  /**
   * How the customer wants this item handed over.
   *
   * Per line, because availability is per line: a farmer who cannot travel can
   * still sell at the farm gate while the office delivers its own stock in the
   * same basket. Defaults to the only option when there is only one, so nobody
   * is asked a question with a single answer.
   */
  method: DeliveryMethod
}

interface CartValue {
  lines: CartLine[]
  count: number
  total: number
  add: (listing: Listing, qty?: number) => void
  setQty: (listingId: number, qty: number) => void
  setMethod: (listingId: number, method: DeliveryMethod) => void
  clear: () => void
}

const CartContext = createContext<CartValue | null>(null)
const STORAGE_KEY = 'ecoshop_cart'

function priceOf(listing: Listing): number {
  return Number(listing.approved_price ?? listing.proposed_price) || 0
}

/** What to start a new cart line on: the only choice, or nothing decided yet. */
function defaultMethod(listing: Listing): DeliveryMethod {
  const options = listing.delivery_options ?? []
  return options.length === 1 ? options[0] : (options[0] ?? 'home_delivery')
}

/** A cart line saved before a listing field existed can still be sitting in
 *  someone's localStorage when that field ships, so what comes back out of
 *  storage is backfilled rather than trusted as-is. */
function sanitize(raw: unknown): CartLine[] {
  if (!Array.isArray(raw)) return []
  return raw
    .filter((l): l is CartLine => !!l?.listing && typeof l.qty === 'number')
    .map((l) => {
      const listing = { ...l.listing, delivery_options: l.listing.delivery_options ?? [] }
      return { ...l, listing, method: l.method ?? defaultMethod(listing) }
    })
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<CartLine[]>(() => {
    try {
      return sanitize(JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]'))
    } catch {
      return []
    }
  })

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(lines))
  }, [lines])

  function add(listing: Listing, qty = 1) {
    setLines((prev) => {
      const existing = prev.find((l) => l.listing.id === listing.id)
      if (existing) {
        return prev.map((l) =>
          l.listing.id === listing.id ? { ...l, qty: l.qty + qty } : l,
        )
      }
      return [...prev, { listing, qty, method: defaultMethod(listing) }]
    })
  }

  function setQty(listingId: number, qty: number) {
    setLines((prev) =>
      qty <= 0
        ? prev.filter((l) => l.listing.id !== listingId)
        : prev.map((l) => (l.listing.id === listingId ? { ...l, qty } : l)),
    )
  }

  function setMethod(listingId: number, method: DeliveryMethod) {
    setLines((prev) =>
      prev.map((l) => (l.listing.id === listingId ? { ...l, method } : l)),
    )
  }

  const clear = () => setLines([])

  const count = lines.reduce((n, l) => n + l.qty, 0)
  const total = lines.reduce((sum, l) => sum + priceOf(l.listing) * l.qty, 0)

  return (
    <CartContext.Provider value={{ lines, count, total, add, setQty, setMethod, clear }}>
      {children}
    </CartContext.Provider>
  )
}

export function useCart(): CartValue {
  const ctx = useContext(CartContext)
  if (!ctx) throw new Error('useCart must be used within CartProvider')
  return ctx
}

export { priceOf }
