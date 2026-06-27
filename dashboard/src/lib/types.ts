export type Role = 'primary' | 'secondary' | 'farmer' | 'customer'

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
}

export interface Listing {
  id: number
  catalogue_item: number
  item_name: string
  section: string
  seller: number
  seller_name: string
  is_department: boolean
  unit: number
  unit_name: string
  proposed_price: string
  approved_price: string | null
  stock_qty: string
  status: ListingStatus
  pull_reason: string
  photos: ListingPhoto[]
  created_at: string
  updated_at: string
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
