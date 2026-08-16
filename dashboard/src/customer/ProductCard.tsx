import { useNavigate } from 'react-router-dom'
import type { Listing } from '../lib/types'

/**
 * One thing for sale, as it appears in a list.
 *
 * Shared by the section list and the shop search, so the two can never drift
 * into showing different prices or different seller names for the same item.
 */
export function ProductCard({
  listing,
  onAdd,
  busy,
}: {
  listing: Listing
  onAdd: (listing: Listing) => void
  busy: boolean
}) {
  const nav = useNavigate()
  const photo = listing.photos?.[0]?.image
  const price = listing.approved_price ?? listing.proposed_price

  return (
    <div className="product">
      <button
        className="product-open"
        onClick={() => nav(`/product/${listing.id}`)}
        aria-label={`Open ${listing.item_name}`}
      >
        {photo ? (
          <img className="thumb" src={photo} alt={listing.item_name} />
        ) : (
          <div className="thumb placeholder">No photo</div>
        )}
        <div className="info">
          <h3>{listing.item_name}</h3>
          {listing.item_name_ml && <div className="ml">{listing.item_name_ml}</div>}
          <div className="price">
            ₹{price} <span className="muted">/ {listing.unit_name}</span>
          </div>
          <div className="muted">Sold by {listing.seller_name}</div>
          {listing.description && <div className="desc">{listing.description}</div>}
        </div>
      </button>
      <div className="add-col">
        <button
          className="btn btn-primary btn-sm"
          onClick={() => onAdd(listing)}
          disabled={busy}
        >
          Add
        </button>
      </div>
    </div>
  )
}
