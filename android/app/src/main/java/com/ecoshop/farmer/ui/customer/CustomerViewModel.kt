package com.ecoshop.farmer.ui.customer

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ecoshop.farmer.data.Address
import com.ecoshop.farmer.data.CheckoutItem
import com.ecoshop.farmer.data.CheckoutRequest
import com.ecoshop.farmer.data.CustomerOrder
import com.ecoshop.farmer.data.Listing
import com.ecoshop.farmer.data.Network
import com.ecoshop.farmer.data.NewAddress
import com.ecoshop.farmer.data.Section
import com.ecoshop.farmer.data.ServiceableArea
import com.ecoshop.farmer.data.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class CartLine(val listing: Listing, val qty: Int)

class CustomerViewModel : ViewModel() {

    // --- Browse ---
    private val _sections = MutableStateFlow<List<Section>>(emptyList())
    val sections: StateFlow<List<Section>> = _sections.asStateFlow()

    fun loadSections() {
        viewModelScope.launch {
            try {
                _sections.value = Network.api.sections().results
            } catch (e: Exception) {
                // Leave empty; the screen shows a retry-friendly empty state.
            }
        }
    }

    suspend fun listingsInSection(slug: String): Result<List<Listing>> = try {
        Result.success(Network.api.listings(slug).results)
    } catch (e: Exception) {
        Result.failure(e)
    }

    // --- Cart ---
    private val _cart = MutableStateFlow<List<CartLine>>(emptyList())
    val cart: StateFlow<List<CartLine>> = _cart.asStateFlow()

    fun addToCart(listing: Listing, qty: Int = 1) {
        val existing = _cart.value.firstOrNull { it.listing.id == listing.id }
        _cart.value = if (existing == null) {
            _cart.value + CartLine(listing, qty)
        } else {
            _cart.value.map {
                if (it.listing.id == listing.id) it.copy(qty = it.qty + qty) else it
            }
        }
    }

    fun setQty(listingId: Int, qty: Int) {
        _cart.value = if (qty <= 0) {
            _cart.value.filterNot { it.listing.id == listingId }
        } else {
            _cart.value.map { if (it.listing.id == listingId) it.copy(qty = qty) else it }
        }
    }

    fun clearCart() {
        _cart.value = emptyList()
    }

    fun cartTotal(): Double = _cart.value.sumOf { line ->
        val price = (line.listing.approved_price ?: line.listing.proposed_price).toDoubleOrNull() ?: 0.0
        price * line.qty
    }

    // --- Addresses ---
    private val _addresses = MutableStateFlow<List<Address>>(emptyList())
    val addresses: StateFlow<List<Address>> = _addresses.asStateFlow()

    fun loadAddresses() {
        viewModelScope.launch {
            try {
                _addresses.value = Network.api.addresses().results
            } catch (e: Exception) {
                // no-op
            }
        }
    }

    suspend fun addAddress(label: String, line: String, pincode: String, phone: String): Result<Address> =
        try {
            val created = Network.api.createAddress(NewAddress(label, line, pincode, phone))
            _addresses.value = _addresses.value + created
            Result.success(created)
        } catch (e: Exception) {
            Result.failure(Exception(e.userMessage()))
        }

    // --- Serviceable delivery areas ---
    private val _areas = MutableStateFlow<List<ServiceableArea>>(emptyList())
    val serviceableAreas: StateFlow<List<ServiceableArea>> = _areas.asStateFlow()

    fun loadServiceableAreas() {
        viewModelScope.launch {
            try {
                _areas.value = Network.api.serviceableAreas().results.filter { it.is_active }
            } catch (e: Exception) {
                // no-op; checkout still enforces serviceability server-side.
            }
        }
    }

    // --- Checkout ---
    suspend fun checkout(addressId: Int, paymentMode: String): Result<CustomerOrder> = try {
        val items = _cart.value.map { CheckoutItem(it.listing.id, it.qty.toString()) }
        val order = Network.api.checkout(CheckoutRequest(addressId, paymentMode, items))
        clearCart()
        Result.success(order)
    } catch (e: Exception) {
        Result.failure(Exception(e.userMessage()))
    }

    // --- Orders history ---
    private val _orders = MutableStateFlow<List<CustomerOrder>>(emptyList())
    val orders: StateFlow<List<CustomerOrder>> = _orders.asStateFlow()

    fun loadOrders() {
        viewModelScope.launch {
            try {
                _orders.value = Network.api.orders().results
            } catch (e: Exception) {
                // no-op
            }
        }
    }
}
