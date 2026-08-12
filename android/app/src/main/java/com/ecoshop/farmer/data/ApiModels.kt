package com.ecoshop.farmer.data

import kotlinx.serialization.Serializable

/** DRF paginated list envelope: {count, next, previous, results}. */
@Serializable
data class Page<T>(
    val count: Int = 0,
    val next: String? = null,
    val previous: String? = null,
    val results: List<T> = emptyList(),
)

@Serializable
data class LoginRequest(val phone: String, val password: String)

@Serializable
data class TokenResponse(val access: String, val refresh: String? = null)

@Serializable
data class RefreshRequest(val refresh: String)

// The server rotates refresh tokens: each refresh returns a NEW refresh token
// and blacklists the old one, so the client must persist the replacement.
@Serializable
data class RefreshResponse(val access: String, val refresh: String? = null)

@Serializable
data class User(
    val id: Int,
    val phone: String,
    val name: String = "",
    val role: String,
    val role_display: String = "",
)

@Serializable
data class Section(
    val id: Int,
    val slug: String,
    val name_ml: String,
    val name_en: String,
    val farmer_allowed: Boolean,
)

@Serializable
data class CatalogueItem(
    val id: Int,
    val section: Int,
    val section_name: String = "",
    val name_ml: String,
    val name_en: String,
    val default_unit: Int,
    val default_unit_name: String = "",
)

@Serializable
data class ListingPhoto(
    val id: Int,
    val image: String,
    val order_index: Int = 0,
    val is_approved: Boolean = true,
)

@Serializable
data class Listing(
    val id: Int,
    val item_name: String = "",
    val section: String = "",
    val seller: Int = 0,
    val seller_name: String = "",
    val proposed_price: String,
    val approved_price: String? = null,
    // Null for customers: remaining stock is not shown in the shop. The seller
    // and the office get the real figure; a customer learns it only through
    // checkQuantity, and only when it limits their own order.
    val stock_qty: String? = null,
    val description: String = "",
    val status: String,
    val unit_name: String = "",
    val pull_reason: String = "",
    val photos: List<ListingPhoto> = emptyList(),
)

@Serializable
data class NewListing(
    val catalogue_item: Int,
    val unit: Int,
    val proposed_price: String,
    val stock_qty: String,
    val description: String = "",
)

@Serializable
data class QuantityCheckRequest(val qty: String)

/** Server's answer to "can I buy this much?". available_qty is present only
 *  when the answer is no — that is the one case the customer needs the number. */
@Serializable
data class QuantityCheck(
    val listing: Int,
    val ok: Boolean,
    val unit_name: String = "",
    val available_qty: String? = null,
)

@Serializable
data class PriceHint(
    val market_avg_price: Double? = null,
    val department_price: Double? = null,
    val suggested_price: Double? = null,
)

@Serializable
data class Address(
    val id: Int,
    val label: String = "",
    val line: String,
    val pincode: String,
    val phone: String,
)

@Serializable
data class OrderItem(
    val id: Int,
    val item_name: String = "",
    val unit_name: String = "",
    val qty: String,
    val unit_price_at_purchase: String,
    val line_total: String,
)

@Serializable
data class Fulfilment(
    val id: Int,
    val order: Int,
    val delivery_status: String,
    val customer_name: String = "",
    val customer_phone: String = "",
    val delivery_address: Address? = null,
    val payment_mode: String = "",
    val payment_status: String = "",
    val items: List<OrderItem> = emptyList(),
)

@Serializable
data class DeliveryUpdate(val delivery_status: String)

@Serializable
data class DepartmentUpi(
    val vpa: String = "",
    val payee_name: String = "",
)

@Serializable
data class SignupRequest(val phone: String, val name: String, val password: String)

@Serializable
data class NewAddress(
    val label: String,
    val line: String,
    val pincode: String,
    val phone: String,
)

@Serializable
data class CheckoutItem(val listing: Int, val qty: String)

@Serializable
data class CheckoutRequest(
    val address: Int,
    val payment_mode: String,
    val items: List<CheckoutItem>,
)

@Serializable
data class OrderFulfilment(
    val id: Int,
    val seller_name: String = "",
    val delivery_status: String,
    val items: List<OrderItem> = emptyList(),
)

@Serializable
data class ServiceableArea(
    val id: Int,
    val pincode: String,
    val place_name: String = "",
    val is_active: Boolean = true,
)

@Serializable
data class CustomerOrder(
    val id: Int,
    val payment_mode: String,
    val payment_status: String,
    val total: String,
    val created_at: String,
    val fulfilments: List<OrderFulfilment> = emptyList(),
)

