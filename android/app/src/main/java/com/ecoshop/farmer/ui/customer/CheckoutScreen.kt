package com.ecoshop.farmer.ui.customer

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.ecoshop.farmer.data.Address
import com.ecoshop.farmer.data.CustomerOrder
import kotlinx.coroutines.launch

// Flip to true once the Razorpay account is live and the payment flow is
// integrated (planned ~2-3 weeks post-launch). The backend independently
// rejects prepaid checkouts while PREPAID_ENABLED is off server-side.
private const val PREPAID_ENABLED = false

private val PAYMENT_MODES = buildList {
    add("cod_cash" to "Cash on delivery")
    add("cod_upi" to "UPI at delivery (pay to the department's UPI)")
    if (PREPAID_ENABLED) add("prepaid" to "Pay now (prepaid)")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CheckoutScreen(cvm: CustomerViewModel, onPlaced: () -> Unit, onBack: () -> Unit) {
    val addresses by cvm.addresses.collectAsState()
    val areas by cvm.serviceableAreas.collectAsState()
    val cart by cvm.cart.collectAsState()
    val total = cvm.cartTotal()
    val scope = rememberCoroutineScope()

    var selectedAddress by remember { mutableStateOf<Int?>(null) }
    var paymentMode by remember { mutableStateOf("cod_cash") }
    var addingAddress by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var placedOrder by remember { mutableStateOf<CustomerOrder?>(null) }

    LaunchedEffect(Unit) {
        cvm.loadAddresses()
        cvm.loadServiceableAreas()
    }
    LaunchedEffect(addresses) {
        if (selectedAddress == null) selectedAddress = addresses.firstOrNull()?.id
    }

    placedOrder?.let { order ->
        OrderPlacedScreen(order = order, onViewOrders = onPlaced)
        return
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Checkout") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Delivery address", style = MaterialTheme.typography.titleMedium)
            if (areas.isNotEmpty()) {
                Text(
                    "We currently deliver to pincodes: " + areas.joinToString(", ") { it.pincode },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            addresses.forEach { address ->
                AddressRow(address, selected = selectedAddress == address.id) { selectedAddress = address.id }
            }
            if (addingAddress) {
                AddAddressForm(
                    onCancel = { addingAddress = false },
                    onSave = { label, line, pin, phone ->
                        scope.launch {
                            error = null
                            cvm.addAddress(label, line, pin, phone)
                                .onSuccess {
                                    selectedAddress = it.id
                                    addingAddress = false
                                }
                                .onFailure { error = it.message ?: "Could not save that address." }
                        }
                    },
                )
            } else {
                OutlinedButton(onClick = { addingAddress = true }) { Text("+ Add a new address") }
            }

            Spacer(Modifier.height(8.dp))
            Text("Payment", style = MaterialTheme.typography.titleMedium)
            PAYMENT_MODES.forEach { (value, label) ->
                Row(
                    Modifier.fillMaxWidth().clickable { paymentMode = value }.padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    RadioButton(selected = paymentMode == value, onClick = { paymentMode = value })
                    Text(label)
                }
            }

            Spacer(Modifier.height(8.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Total to pay", style = MaterialTheme.typography.titleMedium)
                Text("Rs ${"%.2f".format(total)}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }

            error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium) }

            Button(
                onClick = {
                    val addr = selectedAddress ?: return@Button
                    busy = true
                    error = null
                    scope.launch {
                        val result = cvm.checkout(addr, paymentMode)
                        busy = false
                        result.onSuccess { placedOrder = it }
                            .onFailure { error = it.message ?: "Could not place the order." }
                    }
                },
                enabled = !busy && selectedAddress != null && cart.isNotEmpty(),
                modifier = Modifier.fillMaxWidth(),
            ) {
                if (busy) CircularProgressIndicator(modifier = Modifier.height(20.dp)) else Text("Place order")
            }
        }
    }
}

@Composable
private fun OrderPlacedScreen(order: CustomerOrder, onViewOrders: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(
            Icons.Filled.CheckCircle,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.height(72.dp),
        )
        Spacer(Modifier.height(16.dp))
        Text("Order placed", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(8.dp))
        Text(
            "Thank you! Order #${order.id} for Rs ${order.total} is confirmed. " +
                "The farmer will prepare your items for delivery.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
        )
        Spacer(Modifier.height(24.dp))
        Button(onClick = onViewOrders, modifier = Modifier.fillMaxWidth()) {
            Text("View my orders")
        }
    }
}

@Composable
private fun AddressRow(address: Address, selected: Boolean, onSelect: () -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(MaterialTheme.colorScheme.surface)
            .clickable(onClick = onSelect)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected, onClick = onSelect)
        Column(Modifier.padding(start = 4.dp)) {
            if (address.label.isNotBlank()) Text(address.label, fontWeight = FontWeight.SemiBold)
            Text("${address.line}, ${address.pincode}", style = MaterialTheme.typography.bodyMedium)
            Text(address.phone, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun AddAddressForm(onCancel: () -> Unit, onSave: (String, String, String, String) -> Unit) {
    var label by remember { mutableStateOf("Home") }
    var line by remember { mutableStateOf("") }
    var pincode by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }

    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        OutlinedTextField(label, { label = it }, label = { Text("Label (Home, Work)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(line, { line = it }, label = { Text("Address") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(pincode, { pincode = it }, label = { Text("Pincode") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(phone, { phone = it }, label = { Text("Phone") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onCancel) { Text("Cancel") }
            Button(
                onClick = { onSave(label, line, pincode, phone) },
                enabled = line.isNotBlank() && pincode.isNotBlank() && phone.isNotBlank(),
            ) { Text("Save address") }
        }
    }
}
