package com.ecoshop.farmer.data

import kotlinx.serialization.Serializable

@Serializable
data class LoginRequest(val phone: String, val password: String)

@Serializable
data class TokenResponse(val access: String, val refresh: String? = null)

@Serializable
data class RefreshRequest(val refresh: String)

@Serializable
data class RefreshResponse(val access: String)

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
)

@Serializable
data class ListingPhoto(
    val id: Int,
    val image: String,
    val order_index: Int = 0,
)

@Serializable
data class Listing(
    val id: Int,
    val item_name: String = "",
    val section: String = "",
    val proposed_price: String,
    val approved_price: String? = null,
    val stock_qty: String,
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
)
