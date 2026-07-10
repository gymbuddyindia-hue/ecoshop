package com.ecoshop.farmer.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ecoshop.farmer.data.CatalogueItem
import com.ecoshop.farmer.data.DeliveryUpdate
import com.ecoshop.farmer.data.DepartmentUpi
import com.ecoshop.farmer.data.Fulfilment
import com.ecoshop.farmer.data.Listing
import com.ecoshop.farmer.data.LoginRequest
import com.ecoshop.farmer.data.Network
import com.ecoshop.farmer.data.NewListing
import com.ecoshop.farmer.data.PriceHint
import com.ecoshop.farmer.data.SignupRequest
import com.ecoshop.farmer.data.User
import com.ecoshop.farmer.data.userMessage
import okhttp3.MultipartBody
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

data class OrdersState(
    val loading: Boolean = false,
    val items: List<Fulfilment> = emptyList(),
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
            if (me.role != "farmer" && me.role != "customer") {
                Network.tokens.clear()
                Result.failure(IllegalStateException("Controllers sign in on the web dashboard."))
            } else {
                _session.value = SessionState(loading = false, user = me)
                Result.success(Unit)
            }
        } catch (e: Exception) {
            Result.failure(Exception(e.userMessage()))
        }
    }

    /** Customer self-registration, then straight into a session. */
    suspend fun signup(phone: String, name: String, password: String): Result<Unit> {
        return try {
            Network.api.signup(SignupRequest(phone.trim(), name.trim(), password))
            login(phone, password)
        } catch (e: Exception) {
            Result.failure(Exception(e.userMessage()))
        }
    }

    fun logout() {
        Network.tokens.clear()
        _session.value = SessionState(loading = false, user = null)
        _listings.value = ListingsState()
        _orders.value = OrdersState()
    }

    // --- Listings ---

    private val _listings = MutableStateFlow(ListingsState())
    val listings: StateFlow<ListingsState> = _listings.asStateFlow()

    /** The signed-in user's id, used to keep "My listings" to the farmer's own. */
    fun currentUserId(): Int? = _session.value.user?.id

    fun refreshListings() {
        viewModelScope.launch {
            _listings.value = _listings.value.copy(loading = true, error = null)
            try {
                // The listings endpoint returns the farmer's own plus all live
                // listings (for market context). "My listings" shows only the
                // farmer's own — so a farmer never tries to manage someone
                // else's listing (which the server rightly forbids).
                val myId = currentUserId()
                val mine = Network.api.listings().results.filter { myId == null || it.seller == myId }
                _listings.value = ListingsState(items = mine)
            } catch (e: Exception) {
                _listings.value = ListingsState(error = e.userMessage())
            }
        }
    }

    /** Catalogue items a farmer is allowed to list (excludes department-only sections). */
    suspend fun loadFarmerItems(): Result<List<CatalogueItem>> = try {
        val allowed = Network.api.sections().results.filter { it.farmer_allowed }.map { it.id }.toSet()
        Result.success(Network.api.items().results.filter { it.section in allowed })
    } catch (e: Exception) {
        Result.failure(e)
    }

    suspend fun createListing(
        catalogueItem: Int,
        unit: Int,
        price: String,
        stock: String,
        description: String = "",
    ): Result<Unit> = try {
        Network.api.createListing(NewListing(catalogueItem, unit, price, stock, description))
        refreshListings()
        Result.success(Unit)
    } catch (e: Exception) {
        Result.failure(Exception(e.userMessage()))
    }

    suspend fun priceHint(itemId: Int): PriceHint? =
        try {
            Network.api.priceHint(itemId)
        } catch (e: Exception) {
            null
        }

    suspend fun addPhoto(listingId: Int, part: MultipartBody.Part): Result<Unit> = try {
        Network.api.addPhoto(listingId, part)
        refreshListings()
        Result.success(Unit)
    } catch (e: Exception) {
        Result.failure(Exception(e.userMessage()))
    }

    fun listingById(id: Int): Listing? = _listings.value.items.firstOrNull { it.id == id }

    // --- Orders (fulfilments assigned to this farmer) ---

    private val _orders = MutableStateFlow(OrdersState())
    val orders: StateFlow<OrdersState> = _orders.asStateFlow()

    fun refreshOrders() {
        viewModelScope.launch {
            _orders.value = _orders.value.copy(loading = true, error = null)
            try {
                _orders.value = OrdersState(items = Network.api.fulfilments().results)
            } catch (e: Exception) {
                _orders.value = OrdersState(error = e.userMessage())
            }
        }
    }

    // Cached once per session; the department's UPI rarely changes.
    private var cachedDepartmentUpi: DepartmentUpi? = null

    /** The department's UPI (QR shown at COD-UPI deliveries). Null if unavailable. */
    suspend fun departmentUpi(): DepartmentUpi? =
        cachedDepartmentUpi ?: try {
            Network.api.departmentUpi().also { cachedDepartmentUpi = it }
        } catch (e: Exception) {
            null
        }

    suspend fun updateDelivery(fulfilmentId: Int, status: String): Result<Unit> = try {
        Network.api.updateDelivery(fulfilmentId, DeliveryUpdate(status))
        refreshOrders()
        Result.success(Unit)
    } catch (e: Exception) {
        Result.failure(Exception(e.userMessage()))
    }
}
