package com.ecoshop.farmer.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Divider
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import com.ecoshop.farmer.data.DepartmentUpi
import com.ecoshop.farmer.data.Fulfilment
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OrdersScreen(
    vm: AppViewModel,
    onLogout: () -> Unit,
    onTab: (String) -> Unit,
    cartCount: Int = 0,
) {
    val state by vm.orders.collectAsState()
    val scope = rememberCoroutineScope()
    var updatingId by remember { mutableStateOf<Int?>(null) }
    // Fulfilment whose department-UPI QR is being shown, plus the fetched UPI.
    var qrFor by remember { mutableStateOf<Fulfilment?>(null) }
    var departmentUpi by remember { mutableStateOf<DepartmentUpi?>(null) }
    val snackbar = remember { SnackbarHostState() }

    LaunchedEffect(Unit) { vm.refreshOrders() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Orders") },
                actions = { LogoutButton(onConfirm = onLogout) },
            )
        },
        bottomBar = { EcoTabBar("deliveries", cartCount, isFarmer = true, onTab = onTab) },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        qrFor?.let { fulfilment ->
            val upi = departmentUpi
            if (upi != null && upi.vpa.isNotBlank()) {
                val amount = fulfilment.items.sumOf { it.line_total.toDoubleOrNull() ?: 0.0 }
                UpiQrDialog(
                    upi = upi,
                    amount = String.format("%.2f", amount),
                    orderId = fulfilment.order,
                    onDismiss = { qrFor = null },
                )
            }
        }

        Box(modifier = Modifier.fillMaxSize().padding(padding)) {
            when {
                state.loading && state.items.isEmpty() ->
                    CircularProgressIndicator(Modifier.align(Alignment.Center))
                state.error != null ->
                    Text(
                        state.error!!,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                    )
                state.items.isEmpty() ->
                    Text(
                        "No orders yet. When a customer buys your produce, it will show here with delivery details.",
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                    )
                else ->
                    LazyColumn(
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        items(state.items) { fulfilment ->
                            OrderCard(
                                fulfilment = fulfilment,
                                busy = updatingId == fulfilment.id,
                                onAdvance = { target ->
                                    updatingId = fulfilment.id
                                    scope.launch {
                                        vm.updateDelivery(fulfilment.id, target)
                                        updatingId = null
                                    }
                                },
                                onShowQr = {
                                    scope.launch {
                                        val upi = vm.departmentUpi()
                                        if (upi == null || upi.vpa.isBlank()) {
                                            snackbar.showSnackbar(
                                                "The department's UPI is not set up yet. Please ask the office.",
                                            )
                                        } else {
                                            departmentUpi = upi
                                            qrFor = fulfilment
                                        }
                                    }
                                },
                            )
                        }
                    }
            }
        }
    }
}

@Composable
private fun OrderCard(
    fulfilment: Fulfilment,
    busy: Boolean,
    onAdvance: (String) -> Unit,
    onShowQr: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .padding(16.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Order #${fulfilment.order}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            DeliveryPill(fulfilment.delivery_status)
        }

        Spacer(Modifier.height(10.dp))
        fulfilment.items.forEach { item ->
            Text(
                "${item.qty} ${item.unit_name} ${item.item_name}  -  Rs ${item.line_total}",
                style = MaterialTheme.typography.bodyMedium,
            )
        }

        Spacer(Modifier.height(10.dp))
        Divider()
        Spacer(Modifier.height(10.dp))

        Text("Deliver to", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(fulfilment.customer_name.ifBlank { "Customer" }, style = MaterialTheme.typography.bodyLarge)
        Text(fulfilment.customer_phone, style = MaterialTheme.typography.bodyMedium)
        fulfilment.delivery_address?.let { addr ->
            Text("${addr.line}, ${addr.pincode}", style = MaterialTheme.typography.bodyMedium)
        }

        Spacer(Modifier.height(6.dp))
        Text(
            "Payment: ${paymentLabel(fulfilment.payment_mode)}  (${fulfilment.payment_status.replace('_', ' ')})",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        // COD-UPI: the customer pays the DEPARTMENT's UPI at the door. Show its
        // QR (with this fulfilment's amount) so the deliverer never uses a
        // personal UPI. Hidden once the payment is settled.
        if (fulfilment.payment_mode == "cod_upi" && fulfilment.payment_status == "pending") {
            Spacer(Modifier.height(8.dp))
            OutlinedButton(onClick = onShowQr, modifier = Modifier.fillMaxWidth()) {
                Text("Show department UPI QR")
            }
        }

        val next = nextDelivery(fulfilment.delivery_status)
        if (next != null) {
            Spacer(Modifier.height(12.dp))
            Button(onClick = { onAdvance(next.second) }, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                if (busy) {
                    CircularProgressIndicator(modifier = Modifier.height(20.dp))
                } else {
                    Text(next.first)
                }
            }
        }
    }
}

private fun nextDelivery(status: String): Pair<String, String>? = when (status) {
    "pending", "assigned" -> "Start delivery" to "out_for_delivery"
    "out_for_delivery" -> "Mark delivered" to "delivered"
    else -> null
}

private fun paymentLabel(mode: String): String = when (mode) {
    "prepaid" -> "Prepaid"
    "cod_upi" -> "COD, UPI at delivery"
    "cod_cash" -> "COD, cash at delivery"
    else -> mode
}

@Composable
private fun DeliveryPill(status: String) {
    val (bg, fg, label) = when (status) {
        "delivered" -> Triple(Color(0xFFE3F0E8), Color(0xFF1F5C3A), "Delivered")
        "out_for_delivery" -> Triple(Color(0xFFDDE8FB), Color(0xFF1F3A6B), "Out for delivery")
        "assigned" -> Triple(Color(0xFFFBEFD2), Color(0xFF8A5A00), "Assigned")
        "cancelled" -> Triple(Color(0xFFF6DADA), Color(0xFF8A1F1F), "Cancelled")
        else -> Triple(Color(0xFFEDEDED), Color(0xFF555555), "Pending")
    }
    Box(
        modifier = Modifier.clip(RoundedCornerShape(999.dp)).background(bg).padding(horizontal = 10.dp, vertical = 4.dp),
    ) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = fg, fontWeight = FontWeight.SemiBold)
    }
}
