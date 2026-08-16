import type { DeliveryOptionFlags } from '../lib/types'

/**
 * The three ways produce can reach a customer, ticked by a controller.
 *
 * Per listing, because the answer is per listing. A farmer who cannot get to
 * town this week can still sell at the farm gate; some office stock is
 * collection-only; most things allow more than one. Any combination is
 * legitimate, which is why these are three checkboxes and not one dropdown.
 *
 * With none ticked the produce cannot be bought and is kept out of the shop, so
 * the picker says that out loud rather than letting somebody save a listing
 * that quietly never sells.
 */
export function DeliveryOptionsPicker({
  value,
  onChange,
  sellerName,
  isDepartment,
}: {
  value: DeliveryOptionFlags
  onChange: (next: DeliveryOptionFlags) => void
  sellerName?: string
  isDepartment?: boolean
}) {
  const none =
    !value.allow_pickup_farmer && !value.allow_pickup_office && !value.allow_home_delivery

  const set = (key: keyof DeliveryOptionFlags) => (checked: boolean) =>
    onChange({ ...value, [key]: checked })

  const who = sellerName || 'the farmer'

  return (
    <div className="delivery-options">
      <span className="delivery-options-title">How can the customer receive this?</span>

      {/* Collecting from the farmer gives the customer that farmer's address
          and phone once the order is approved, so the label says so. Somebody
          should not discover that after the fact. */}
      {!isDepartment && (
        <label className="delivery-option">
          <input
            type="checkbox"
            checked={value.allow_pickup_farmer}
            onChange={(e) => set('allow_pickup_farmer')(e.target.checked)}
          />
          <span>
            Collect from {who}
            <span className="delivery-option-hint">
              The customer is given {who}'s address and mobile number once you approve
              the order. Only tick this if they have agreed to that.
            </span>
          </span>
        </label>
      )}

      <label className="delivery-option">
        <input
          type="checkbox"
          checked={value.allow_pickup_office}
          onChange={(e) => set('allow_pickup_office')(e.target.checked)}
        />
        <span>
          Collect from the Eco-Shop
          <span className="delivery-option-hint">
            The customer comes to the office. Mark it ready to collect when it is
            actually on the counter.
          </span>
        </span>
      </label>

      <label className="delivery-option">
        <input
          type="checkbox"
          checked={value.allow_home_delivery}
          onChange={(e) => set('allow_home_delivery')(e.target.checked)}
        />
        <span>
          Delivered to the customer
          <span className="delivery-option-hint">
            {isDepartment
              ? "Charged by the customer's pincode, from the Delivery areas page."
              : 'Charged by how far this seller is from the customer, from the Distance charges page.'}
          </span>
        </span>
      </label>

      {none ? (
        <p className="void-warning">
          With none of these ticked the produce cannot be bought, and it is kept out of
          the shop. Tick at least one.
        </p>
      ) : (
        <p className="muted small">
          Collecting is never charged. Only delivery carries a charge.
        </p>
      )}
    </div>
  )
}

/** The flags a listing starts with in a form: whatever it already has. */
export function optionsOf(listing: DeliveryOptionFlags): DeliveryOptionFlags {
  return {
    allow_pickup_farmer: listing.allow_pickup_farmer,
    allow_pickup_office: listing.allow_pickup_office,
    allow_home_delivery: listing.allow_home_delivery,
  }
}

export function hasAnyOption(value: DeliveryOptionFlags): boolean {
  return (
    value.allow_pickup_farmer || value.allow_pickup_office || value.allow_home_delivery
  )
}
