package com.ecoshop.farmer.data

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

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
}
