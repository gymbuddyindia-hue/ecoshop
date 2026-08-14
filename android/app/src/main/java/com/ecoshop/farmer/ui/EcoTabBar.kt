package com.ecoshop.farmer.ui

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ReceiptLong
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.LocalShipping
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.filled.Storefront
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

/**
 * The one bottom bar, for customers and farmers alike.
 *
 * A customer gets three tabs: Shop, Cart, Purchases. A farmer gets those same
 * three plus the two selling ones, because a farmer is a villager who buys as
 * well as sells.
 *
 * The labels are deliberately not symmetrical. A farmer has two lists that
 * could both be called "orders": produce they must pick and hand over, and
 * things they bought. Naming those "Deliver" and "Purchases" means neither
 * screen has to be opened to work out which one it is.
 */
@Composable
fun EcoTabBar(
    current: String,
    cartCount: Int,
    isFarmer: Boolean,
    onTab: (String) -> Unit,
) {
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
            selected = current == "purchases",
            onClick = { onTab("purchases") },
            icon = { Icon(Icons.AutoMirrored.Filled.ReceiptLong, contentDescription = null) },
            label = { Text("Purchases") },
        )
        if (isFarmer) {
            NavigationBarItem(
                selected = current == "listings",
                onClick = { onTab("listings") },
                icon = { Icon(Icons.Default.Inventory2, contentDescription = null) },
                label = { Text("Listings") },
            )
            NavigationBarItem(
                selected = current == "deliveries",
                onClick = { onTab("deliveries") },
                icon = { Icon(Icons.Default.LocalShipping, contentDescription = null) },
                label = { Text("Deliver") },
            )
        }
    }
}
