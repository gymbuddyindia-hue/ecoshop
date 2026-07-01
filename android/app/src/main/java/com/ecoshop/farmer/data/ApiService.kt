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

    @GET("api/catalogue/items/")
    suspend fun items(): List<CatalogueItem>

    @GET("api/catalogue/sections/")
    suspend fun sections(): List<Section>

    @GET("api/listings/")
    suspend fun listings(): List<Listing>

    @POST("api/listings/")
    suspend fun createListing(@Body body: NewListing): Listing

    @GET("api/listings/price-hint/")
    suspend fun priceHint(@Query("catalogue_item") itemId: Int): PriceHint

    @Multipart
    @POST("api/listings/{id}/photos/")
    suspend fun addPhoto(@Path("id") id: Int, @Part image: MultipartBody.Part): ListingPhoto

    @GET("api/orders/fulfilments/")
    suspend fun fulfilments(): List<Fulfilment>

    @PATCH("api/orders/fulfilments/{id}/")
    suspend fun updateDelivery(@Path("id") id: Int, @Body body: DeliveryUpdate): Fulfilment
}
