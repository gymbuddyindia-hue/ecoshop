package com.ecoshop.farmer.data

import com.ecoshop.farmer.BuildConfig
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit

/**
 * Single place that builds the Retrofit API. Attaches the bearer token and, on a
 * 401, transparently refreshes the access token once before retrying.
 */
object Network {
    private lateinit var tokenStore: TokenStore

    private val json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
    }

    fun init(store: TokenStore) {
        tokenStore = store
    }

    val tokens: TokenStore get() = tokenStore

    val api: ApiService by lazy { buildApi(authenticated = true) }

    // A bare client (no auth interceptor) used only to refresh the token.
    private val refreshApi: ApiService by lazy { buildApi(authenticated = false) }

    private fun buildApi(authenticated: Boolean): ApiService {
        val builder = OkHttpClient.Builder()
        if (authenticated) builder.addInterceptor(authInterceptor)
        val contentType = "application/json".toMediaType()
        return Retrofit.Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(builder.build())
            .addConverterFactory(json.asConverterFactory(contentType))
            .build()
            .create(ApiService::class.java)
    }

    private val authInterceptor = Interceptor { chain ->
        val original = chain.request()
        val isAuthCall = original.url.encodedPath.contains("/auth/token")
        val access = tokenStore.access

        val request = if (access != null && !isAuthCall) {
            original.newBuilder().header("Authorization", "Bearer $access").build()
        } else {
            original
        }

        var response = chain.proceed(request)
        if (response.code == 401 && !isAuthCall) {
            val newAccess = refreshToken()
            if (newAccess != null) {
                response.close()
                val retried = original.newBuilder()
                    .header("Authorization", "Bearer $newAccess")
                    .build()
                response = chain.proceed(retried)
            }
        }
        response
    }

    @Synchronized
    private fun refreshToken(): String? {
        val refresh = tokenStore.refresh ?: return null
        return try {
            val result = runBlocking { refreshApi.refresh(RefreshRequest(refresh)) }
            // Rotation: store the new refresh token too — the old one is now
            // blacklisted server-side and would fail on the next refresh.
            tokenStore.save(result.access, result.refresh)
            result.access
        } catch (e: Exception) {
            tokenStore.clear()
            null
        }
    }
}
