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
import com.ecoshop.farmer.data.QuantityCheck
import com.ecoshop.farmer.data.QuantityCheckRequest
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

    // Always asks the shop feed, for every buyer. For a customer it changes
    // nothing; for a farmer it leaves their own produce out, so they cannot add
    // to the cart something checkout would refuse.
    suspend fun listingsInSection(slug: String): Result<List<Listing>> = try {
        Result.success(Network.api.listings(slug, shop = "1").results)
    } catch (e: Exception) {
        Result.failure(e)
    }

    // --- Cart ---
    private val _cart = MutableStateFlow<List<CartLine>>(emptyList())
    val cart: StateFlow<List<CartLine>> = _cart.asStateFlow()

    /**
     * Put [qty] more in the cart and say what happened.
     *
     * The shop never shows remaining stock, so the customer only hears about it
     * here: if what they now want is more than is left, the line is capped at
     * what is available and the message names that quantity. A failed check
     * never blocks the add — checkout re-validates under a row lock.
     */
    suspend fun addToCart(listing: Listing, qty: Int = 1): String {
        val wanted = qtyInCart(listing.id) + qty
        val check = checkAvailable(listing.id, wanted)
        if (check != null && !check.ok) {
            setQtyLocal(listing.id, availableWhole(check))
            return shortfallMessage(listing.item_name, check)
        }
        setQtyLocal(listing.id, wanted, listing)
        return "Added ${listing.item_name} to cart"
    }

    /** Change a cart line to [qty], capped at what is left. Returns a message to
     *  show only when the cap bites; null when the change went through as asked. */
    suspend fun setQty(listingId: Int, qty: Int): String? {
        if (qty <= 0) {
            setQtyLocal(listingId, 0)
            return null
        }
        val line = _cart.value.firstOrNull { it.listing.id == listingId } ?: return null
        // Only an increase can run past the stock; a decrease always fits.
        if (qty > line.qty) {
            val check = checkAvailable(listingId, qty)
            if (check != null && !check.ok) {
                setQtyLocal(listingId, availableWhole(check))
                return shortfallMessage(line.listing.item_name, check)
            }
        }
        setQtyLocal(listingId, qty)
        return null
    }

    private suspend fun checkAvailable(listingId: Int, qty: Int): QuantityCheck? = try {
        Network.api.checkQuantity(listingId, QuantityCheckRequest(qty.toString()))
    } catch (e: Exception) {
        null // Offline or server hiccup: let the add through, checkout decides.
    }

    /** Cart quantities are whole units, so round a fractional remainder down —
     *  offering 2 of something with 2.5 left is safe; 3 would fail at checkout. */
    private fun availableWhole(check: QuantityCheck): Int =
        (check.available_qty?.toDoubleOrNull() ?: 0.0).toInt()

    private fun shortfallMessage(itemName: String, check: QuantityCheck): String {
        val left = check.available_qty?.toDoubleOrNull() ?: 0.0
        if (left <= 0) return "$itemName has just sold out."
        val amount = if (left % 1.0 == 0.0) left.toInt().toString() else left.toString()
        val whole = availableWhole(check)
        val tail = if (whole > 0) " Your cart now has $whole." else ""
        return "Only $amount ${check.unit_name} of $itemName left.$tail"
    }

    private fun qtyInCart(listingId: Int): Int =
        _cart.value.firstOrNull { it.listing.id == listingId }?.qty ?: 0

    private fun setQtyLocal(listingId: Int, qty: Int, listing: Listing? = null) {
        val existing = _cart.value.firstOrNull { it.listing.id == listingId }
        _cart.value = when {
            qty <= 0 -> _cart.value.filterNot { it.listing.id == listingId }
            existing == null && listing != null -> _cart.value + CartLine(listing, qty)
            else -> _cart.value.map { if (it.listing.id == listingId) it.copy(qty = qty) else it }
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
