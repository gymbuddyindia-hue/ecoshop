package com.ecoshop.farmer.data

import okhttp3.MultipartBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

interface ApiService {
    @POST("api/auth/token/")
    suspend fun login(@Body body: LoginRequest): TokenResponse

    @POST("api/auth/token/refresh/")
    suspend fun refresh(@Body body: RefreshRequest): RefreshResponse

    @GET("api/auth/me/")
    suspend fun me(): User

    // List endpoints are paginated ({count, next, previous, results}). The
    // page size (default 100, max 500) comfortably covers a panchayat-scale
    // catalogue; raise per-call with ?page_size= if a screen ever needs more.

    @GET("api/catalogue/items/")
    suspend fun items(): Page<CatalogueItem>

    @GET("api/catalogue/sections/")
    suspend fun sections(): Page<Section>

    // shop=1 asks for produce this account can actually buy. It drops anything
    // the caller is selling themselves, so a farmer never sees their own stock
    // in the shop and cannot put it in their cart.
    @GET("api/listings/")
    suspend fun listings(
        @Query("section") section: String? = null,
        @Query("shop") shop: String? = null,
    ): Page<Listing>

    @POST("api/listings/")
    suspend fun createListing(@Body body: NewListing): Listing

    @POST("api/auth/signup/")
    suspend fun signup(@Body body: SignupRequest): User

    @GET("api/orders/addresses/")
    suspend fun addresses(): Page<Address>

    @POST("api/orders/addresses/")
    suspend fun createAddress(@Body body: NewAddress): Address

    @POST("api/orders/")
    suspend fun checkout(@Body body: CheckoutRequest): CustomerOrder

    @GET("api/orders/")
    suspend fun orders(): Page<CustomerOrder>

    @GET("api/orders/serviceable-areas/")
    suspend fun serviceableAreas(): Page<ServiceableArea>

    @POST("api/listings/{id}/check-quantity/")
    suspend fun checkQuantity(@Path("id") id: Int, @Body body: QuantityCheckRequest): QuantityCheck

    @GET("api/listings/price-hint/")
    suspend fun priceHint(@Query("catalogue_item") itemId: Int): PriceHint

    @Multipart
    @POST("api/listings/{id}/photos/")
    suspend fun addPhoto(@Path("id") id: Int, @Part image: MultipartBody.Part): ListingPhoto

    @GET("api/orders/fulfilments/")
    suspend fun fulfilments(): Page<Fulfilment>

    @GET("api/orders/department-upi/")
    suspend fun departmentUpi(): DepartmentUpi

    @PATCH("api/orders/fulfilments/{id}/")
    suspend fun updateDelivery(@Path("id") id: Int, @Body body: DeliveryUpdate): Fulfilment
}
