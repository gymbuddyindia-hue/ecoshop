package com.ecoshop.farmer.ui

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.LocalShipping
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun FarmerTabBar(current: String, onTab: (String) -> Unit) {
    NavigationBar {
        NavigationBarItem(
            selected = current == "listings",
            onClick = { onTab("listings") },
            icon = { Icon(Icons.Default.Inventory2, contentDescription = null) },
            label = { Text("Listings") },
        )
        NavigationBarItem(
            selected = current == "orders",
            onClick = { onTab("orders") },
            icon = { Icon(Icons.Default.LocalShipping, contentDescription = null) },
            label = { Text("Orders") },
        )
    }
}
