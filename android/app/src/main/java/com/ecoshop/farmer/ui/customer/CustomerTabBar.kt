package com.ecoshop.farmer.ui.customer

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ReceiptLong
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.filled.Storefront
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun CustomerTabBar(current: String, cartCount: Int, onTab: (String) -> Unit) {
    NavigationBar {
        NavigationBarItem(
            selected = current == "shop",
            onClick = { onTab("shop") },
            icon = { Icon(Icons.Default.Storefront, contentDescription = null) },
            label = { Text("Shop") },
        )
        NavigationBarItem(
            selected = current == "cart",
            onClick = { onTab("cart") },
            icon = {
                BadgedBox(badge = { if (cartCount > 0) Badge { Text("$cartCount") } }) {
                    Icon(Icons.Default.ShoppingCart, contentDescription = null)
                }
            },
            label = { Text("Cart") },
        )
        NavigationBarItem(
            selected = current == "orders",
            onClick = { onTab("orders") },
            icon = { Icon(Icons.Default.ReceiptLong, contentDescription = null) },
            label = { Text("Orders") },
        )
    }
}
