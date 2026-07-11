import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { Listing } from '../lib/types'

export interface CartLine {
  listing: Listing
  qty: number
}

interface CartValue {
  lines: CartLine[]
  count: number
  total: number
  add: (listing: Listing, qty?: number) => void
  setQty: (listingId: number, qty: number) => void
  clear: () => void
}

const CartContext = createContext<CartValue | null>(null)
const STORAGE_KEY = 'ecoshop_cart'

function priceOf(listing: Listing): number {
  return Number(listing.approved_price ?? listing.proposed_price) || 0
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<CartLine[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]')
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
      return [...prev, { listing, qty }]
    })
  }

  function setQty(listingId: number, qty: number) {
    setLines((prev) =>
      qty <= 0
        ? prev.filter((l) => l.listing.id !== listingId)
        : prev.map((l) => (l.listing.id === listingId ? { ...l, qty } : l)),
    )
  }

  const clear = () => setLines([])

  const count = lines.reduce((n, l) => n + l.qty, 0)
  const total = lines.reduce((sum, l) => sum + priceOf(l.listing) * l.qty, 0)

  return (
    <CartContext.Provider value={{ lines, count, total, add, setQty, clear }}>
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
