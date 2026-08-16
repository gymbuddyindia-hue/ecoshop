export type Role = 'primary' | 'secondary' | 'farmer' | 'customer'

// --- Customer shop (PWA) ---
export interface Address {
  id: number
  label: string
  line: string
  pincode: string
  phone: string
  /** The one checkout offers first. Exactly one per customer who has any. */
  is_default: boolean
}

export interface OrderItemView {
  id: number
  item_name: string
  unit_name: string
  qty: string
  unit_price_at_purchase: string
  line_total: string
}

/** Where to go and who to ring, when produce is collected from a farmer. */
export interface CollectFrom {
  name: string
  phone: string
  address: string
  pincode: string
}

export interface OrderFulfilment {
  id: number
  seller_name: string
  delivery_status: string
  /** How this part of the order reaches the customer. */
  method: DeliveryMethod
  method_display: string
  /** Only for a farm collection, and only once the office has approved. */
  collect_from: CollectFrom | null
  /** Whether the customer is coming to it, rather than it going to them. */
  is_collection?: boolean
  items: OrderItemView[]
  /** This seller's own produce total, and the charge for their own trip.
   *  Delivery is priced per seller, so these do not repeat the order total. */
  items_total: string
  delivery_charge: string
  /** How far this seller is from the customer, when distance pricing applied. */
  distance_km: string | null
}

export type FulfilmentMethod = 'delivery' | 'pickup'

/** One seller's share of a checkout quote: their produce and their own trip. */
export interface QuoteSeller {
  seller_name: string
  method: DeliveryMethod
  items_total: string
  delivery_charge: string
  /** How far this seller is from the address, when distance pricing applied. */
  distance_km: string | null
}

/**
 * What a cart would cost, answered by the server before anything is placed.
 *
 * The delivery charge on a farmer's produce depends on how far that farmer is
 * from the delivery address, which the browser cannot know. Asking the server
 * is what keeps the total on the checkout screen equal to the amount collected
 * at the door.
 */
export interface Quote {
  items_total: string
  delivery_charge: string
  total: string
  sellers: QuoteSeller[]
}

export interface CustomerOrder {
  id: number
  payment_mode: string
  payment_status: string
  fulfilment_method: FulfilmentMethod
  /** What the produce came to, before any delivery charge. */
  items_total: string
  delivery_charge: string
  /** What the customer pays: items_total + delivery_charge. */
  total: string
  is_test: boolean
  is_void: boolean
  void_reason: string
  voided_at: string | null
  voided_by_name: string | null
  created_at: string
  fulfilments: OrderFulfilment[]
}

/** The same order seen from the office: who placed it and where it goes. */
export interface ControllerOrder extends CustomerOrder {
  customer: number
  customer_name: string
  customer_phone: string
  address_detail: Address | null
  /** True while any seller in the order still cannot see it. */
  needs_approval: boolean
  approved_at: string | null
  approved_by_name: string | null
}

export interface User {
  id: number
  phone: string
  name: string
  role: Role
  role_display: string
  is_active: boolean
}

export type ListingStatus =
  | 'draft'
  | 'pending'
  | 'live'
  | 'out_of_stock'
  | 'pulled'
  | 'rejected'

export interface ListingPhoto {
  id: number
  image: string
  order_index: number
  is_approved: boolean
}

export interface PendingPhoto {
  id: number
  image: string
  listing: number
  item_name: string
  seller_name: string
  listing_status: ListingStatus
  created_at: string
}

/** How a customer may receive one particular listing. Set by a controller. */
export type DeliveryMethod = 'pickup_farmer' | 'pickup_office' | 'home_delivery'

export interface DeliveryOptionFlags {
  allow_pickup_farmer: boolean
  allow_pickup_office: boolean
  allow_home_delivery: boolean
}

export const DELIVERY_METHOD_LABELS: Record<DeliveryMethod, string> = {
  pickup_farmer: 'Collect from the farmer',
  pickup_office: 'Collect from the Eco-Shop',
  home_delivery: 'Delivered to you',
}

export interface Listing extends DeliveryOptionFlags {
  id: number
  catalogue_item: number
  item_name: string
  /** The Malayalam name, shown under the English one. Blank if not filled in. */
  item_name_ml: string
  /** The ways this may be received, as the server computed them. */
  delivery_options: DeliveryMethod[]
  section: string
  seller: number
  seller_name: string
  // Set when a controller listed on a farmer's behalf; null otherwise.
  listed_by: number | null
  listed_by_name: string | null
  is_department: boolean
  unit: number
  unit_name: string
  proposed_price: string
  approved_price: string | null
  // Null for customers: remaining stock is never shown in the shop. The seller
  // and the office get the real figure; a customer learns it only via
  // checkQuantity, and only when it caps their own order.
  stock_qty: string | null
  description: string
  status: ListingStatus
  pull_reason: string
  photos: ListingPhoto[]
  created_at: string
  updated_at: string
}

/** Server's answer to "can I buy this much?". available_qty comes back only when
 *  the answer is no — the one case where the customer needs the number. */
export interface QuantityCheck {
  listing: number
  qty: string
  ok: boolean
  unit_name: string
  available_qty?: string
}

/** An in-app notification addressed to the signed-in user. */
export interface AppNotification {
  id: number
  kind: 'order_placed' | 'order_released' | 'approval_requested'
  title: string
  body: string
  /** The order it is about, when there is one to open. */
  order: number | null
  is_read: boolean
  created_at: string
}

export interface NotificationPreferences {
  order_placed: boolean
  updated_at: string
}

export interface Farmer {
  id: number
  phone: string
  name: string
  is_active: boolean
  /** Orders from this account are excluded from every money report. */
  is_test_account: boolean
  /** Where this farmer collects from. Delivery on their produce is priced from
   *  how far this is from the customer; blank falls back to pincode terms. */
  pickup_address: string
  pickup_pincode: string
  created_at: string
}

export interface Controller {
  id: number
  phone: string
  name: string
  role: 'primary' | 'secondary'
  role_display: string
  is_active: boolean
  created_at: string
}

export interface Section {
  id: number
  slug: string
  name_ml: string
  name_en: string
  farmer_allowed: boolean
  order_index: number
}

export interface Unit {
  id: number
  name: string
  is_active: boolean
  created_by: number
  created_at: string
}

export interface CatalogueItem {
  id: number
  section: number
  section_name: string
  name_ml: string
  name_en: string
  default_unit: number
  default_unit_name: string
  is_active: boolean
  created_by: number
  created_at: string
}

// --- Farmer app (PWA) ---
export interface PriceHint {
  market_avg_price: number | string | null
  department_price: number | string | null
  suggested_price: number | string | null
}

export interface FarmerFulfilment {
  id: number
  order: number
  delivery_status: string
  /** How this part reaches the customer, and whether they are coming to it. */
  method: DeliveryMethod
  method_display: string
  is_collection: boolean
  customer_name: string
  customer_phone: string
  delivery_address: Address | null
  payment_mode: string
  payment_status: string
  items: OrderItemView[]
}

export interface DepartmentUpi {
  vpa: string
  payee_name: string
}

export interface ServiceableArea {
  id: number
  pincode: string
  place_name: string
  is_active: boolean
  /** Spend this much and delivery here is free. Zero means no minimum. */
  minimum_order_value: string
  /** Added when the produce total is below the minimum. Zero means free. */
  delivery_charge: string
  /** Where this pincode is. Null until a controller records it; distance
   *  pricing for farmers' produce only applies once both ends are located. */
  latitude: string | null
  longitude: string | null
  created_at: string
}

/** One row of the department's distance pricing table. `to_km` null means
 *  "and above", so the last band catches any distance. */
export interface DeliveryDistanceBand {
  id: number
  from_km: string
  to_km: string | null
  minimum_order_value: string
  delivery_charge: string
  is_active: boolean
  created_at: string
}

export interface LedgerEntry {
  id: number
  timestamp: string
  order: number
  item_name: string
  section: string
  seller: number
  seller_name: string
  gross_amount: string
  department_share: string
  farmer_share: string
  payment_mode: string
  payment_ref: string
}

export interface LedgerReport {
  count: number
  totals: {
    gross: number | string
    department: number | string
    farmer: number | string
  }
  entries: LedgerEntry[]
}

/**
 * One farmer's standing with the department: what they have earned, what they
 * have actually been handed, and the difference.
 *
 * All-time, and deliberately not affected by the date filters. Those answer
 * "what happened in March"; this answers "what do we owe this person today",
 * which is the question somebody is holding cash to settle.
 */
export interface PayoutRow {
  seller: number
  seller_name: string
  seller_phone: string
  total_earned: number | string
  total_paid: number | string
  outstanding: number | string
}

export type PayoutMethod = 'cash' | 'upi' | 'bank'

/** A payment the department has already handed to a farmer. */
export interface Payout {
  id: number
  seller: number
  seller_name: string
  seller_phone: string
  amount: string
  paid_on: string
  method: PayoutMethod
  method_display: string
  reference: string
  note: string
  recorded_by: number
  recorded_by_name: string
  created_at: string
  is_cancelled: boolean
  cancel_reason: string
  cancelled_at: string | null
}

export interface CommissionRatio {
  id: number
  department_pct: number
  farmer_pct: number
  effective_from: string
  set_by: number | null
  created_at: string
}

export interface InventorySeller {
  listing_id: number
  seller_name: string
  is_department: boolean
  stock_qty: number | string
  price: number | string | null
  unit_name: string
}

export interface InventoryItem {
  catalogue_item: number
  item_name: string
  item_name_ml: string
  section: string
  unit_name: string
  total_stock: number | string
  seller_count: number
  avg_listed_price: number | string
  avg_sold_price: number | string | null
  sellers: InventorySeller[]
}
