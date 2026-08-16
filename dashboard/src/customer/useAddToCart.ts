import { useState } from 'react'
import { useCart } from './cart'
import { availableWhole, checkQuantity, shortfallMessage } from './stock'
import type { Listing } from '../lib/types'

/**
 * Putting something in the basket, with the stock check that goes with it.
 *
 * The shop shows no stock figure on purpose, so this is where a customer finds
 * out there is not enough left, and only when what they now want is more than
 * there is. Shared by the section list and the shop search so both behave the
 * same way when produce runs out mid-shop.
 */
export function useAddToCart() {
  const { lines, add, setQty } = useCart()
  const [added, setAdded] = useState('')
  const [limit, setLimit] = useState('')
  const [checking, setChecking] = useState<number | null>(null)

  async function onAdd(listing: Listing) {
    const inCart = lines.find((l) => l.listing.id === listing.id)?.qty ?? 0
    setChecking(listing.id)
    const check = await checkQuantity(listing.id, inCart + 1)
    setChecking(null)
    if (check && !check.ok) {
      setQty(listing.id, availableWhole(check))
      setAdded('')
      setLimit(shortfallMessage(listing.item_name, check))
      return
    }
    setLimit('')
    add(listing)
    setAdded(listing.item_name)
    window.setTimeout(() => setAdded(''), 1600)
  }

  return { onAdd, added, limit, setLimit, checking }
}
