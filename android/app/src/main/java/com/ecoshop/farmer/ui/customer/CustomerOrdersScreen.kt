package com.ecoshop.farmer.ui.customer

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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.ecoshop.farmer.data.CustomerOrder

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CustomerOrdersScreen(cvm: CustomerViewModel, onLogout: () -> Unit, onTab: (String) -> Unit) {
    val orders by cvm.orders.collectAsState()
    val cart by cvm.cart.collectAsState()

    LaunchedEffect(Unit) { cvm.loadOrders() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My orders") },
                actions = {
                    IconButton(onClick = onLogout) {
                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = "Sign out")
                    }
                },
            )
        },
        bottomBar = { CustomerTabBar(current = "orders", cartCount = cart.size, onTab = onTab) },
    ) { padding ->
        if (orders.isEmpty()) {
            Box(Modifier.fillMaxSize().padding(padding)) {
                Text(
                    "No orders yet. Your purchases will appear here.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.align(Alignment.Center).padding(24.dp),
                )
            }
            return@Scaffold
        }

        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            items(orders) { OrderCard(it) }
        }
    }
}

@Composable
private fun OrderCard(order: CustomerOrder) {
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .padding(16.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Order #${order.id}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Text("Rs ${order.total}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        }
        Text(
            "${paymentLabel(order.payment_mode)}  -  ${order.payment_status.replace('_', ' ')}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(8.dp))
        order.fulfilments.forEach { f ->
            f.items.forEach { item ->
                Text("${item.qty} ${item.unit_name} ${item.item_name}", style = MaterialTheme.typography.bodyMedium)
            }
            Text(
                "From ${f.seller_name.ifBlank { "seller" }}  -  ${f.delivery_status.replace('_', ' ')}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.height(4.dp))
        }
    }
}

private fun paymentLabel(mode: String): String = when (mode) {
    "prepaid" -> "Prepaid"
    "cod_upi" -> "COD, UPI at delivery"
    "cod_cash" -> "COD, cash at delivery"
    else -> mode
}
