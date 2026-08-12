/**
 * Stock is not part of the shopfront: a customer never sees how much a farmer is
 * holding. The one exception is the moment it limits their own order, and this
 * is the path to it — ask the server whether a quantity can be bought, and only
 * then learn what is left.
 */

import { api } from '../lib/api'
import type { QuantityCheck } from '../lib/types'

/** Returns null when the check could not be made (offline, server hiccup). The
 *  caller should let the customer carry on: checkout re-validates under a row
 *  lock, which is what actually prevents overselling. */
export async function checkQuantity(
  listingId: number,
  qty: number,
): Promise<QuantityCheck | null> {
  try {
    return await api<QuantityCheck>(`/api/listings/${listingId}/check-quantity/`, {
      method: 'POST',
      body: { qty },
    })
  } catch {
    return null
  }
}

/** Whole units only — offering 2 of something with 2.5 left is safe, 3 is not. */
export function availableWhole(check: QuantityCheck): number {
  return Math.floor(Number(check.available_qty ?? 0))
}

export function shortfallMessage(itemName: string, check: QuantityCheck): string {
  const left = Number(check.available_qty ?? 0)
  if (left <= 0) return `${itemName} has just sold out.`
  const whole = availableWhole(check)
  const tail = whole > 0 ? ` Your cart now has ${whole}.` : ''
  return `Only ${left} ${check.unit_name} of ${itemName} left.${tail}`
}
