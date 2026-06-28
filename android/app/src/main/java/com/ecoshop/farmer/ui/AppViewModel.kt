package com.ecoshop.farmer.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ecoshop.farmer.data.CatalogueItem
import com.ecoshop.farmer.data.Listing
import com.ecoshop.farmer.data.LoginRequest
import com.ecoshop.farmer.data.Network
import com.ecoshop.farmer.data.NewListing
import com.ecoshop.farmer.data.User
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class SessionState(
    val loading: Boolean = true,
    val user: User? = null,
)

data class ListingsState(
    val loading: Boolean = false,
    val items: List<Listing> = emptyList(),
    val error: String? = null,
)

/** Holds the logged-in farmer session. */
class AppViewModel : ViewModel() {
    private val _session = MutableStateFlow(SessionState())
    val session: StateFlow<SessionState> = _session.asStateFlow()

    init {
        restore()
    }

    private fun restore() {
        if (!Network.tokens.isLoggedIn) {
            _session.value = SessionState(loading = false)
            return
        }
        viewModelScope.launch {
            try {
                val me = Network.api.me()
                _session.value = SessionState(loading = false, user = me)
            } catch (e: Exception) {
                Network.tokens.clear()
                _session.value = SessionState(loading = false, user = null)
            }
        }
    }

    suspend fun login(phone: String, password: String): Result<Unit> {
        return try {
            val tokens = Network.api.login(LoginRequest(phone.trim(), password))
            Network.tokens.save(tokens.access, tokens.refresh)
            val me = Network.api.me()
            if (me.role != "farmer") {
                Network.tokens.clear()
                Result.failure(IllegalStateException("This app is for farmers only."))
            } else {
                _session.value = SessionState(loading = false, user = me)
                Result.success(Unit)
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    fun logout() {
        Network.tokens.clear()
        _session.value = SessionState(loading = false, user = null)
        _listings.value = ListingsState()
    }

    // --- Listings ---

    private val _listings = MutableStateFlow(ListingsState())
    val listings: StateFlow<ListingsState> = _listings.asStateFlow()

    fun refreshListings() {
        viewModelScope.launch {
            _listings.value = _listings.value.copy(loading = true, error = null)
            try {
                _listings.value = ListingsState(items = Network.api.listings())
            } catch (e: Exception) {
                _listings.value = ListingsState(error = e.message ?: "Could not load listings.")
            }
        }
    }

    /** Catalogue items a farmer is allowed to list (excludes department-only sections). */
    suspend fun loadFarmerItems(): Result<List<CatalogueItem>> = try {
        val allowed = Network.api.sections().filter { it.farmer_allowed }.map { it.id }.toSet()
        Result.success(Network.api.items().filter { it.section in allowed })
    } catch (e: Exception) {
        Result.failure(e)
    }

    suspend fun createListing(
        catalogueItem: Int,
        unit: Int,
        price: String,
        stock: String,
    ): Result<Unit> = try {
        Network.api.createListing(NewListing(catalogueItem, unit, price, stock))
        refreshListings()
        Result.success(Unit)
    } catch (e: Exception) {
        Result.failure(e)
    }
}
