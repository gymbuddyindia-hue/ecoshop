package com.ecoshop.farmer.ui

import androidx.compose.runtime.Composable
import androidx.navigation.NavController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

/** Navigation for a signed-in farmer. */
@Composable
fun FarmerApp(vm: AppViewModel) {
    val nav = rememberNavController()
    NavHost(navController = nav, startDestination = "listings") {
        composable("listings") {
            ListingsScreen(
                vm = vm,
                onAddNew = { nav.navigate("new") },
                onOpen = { id -> nav.navigate("listing/$id") },
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
            )
        }
        composable("orders") {
            OrdersScreen(
                vm = vm,
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
            )
        }
        composable("new") {
            NewListingScreen(
                vm = vm,
                onDone = { nav.popBackStack() },
                onCancel = { nav.popBackStack() },
            )
        }
        composable("listing/{id}") { entry ->
            val id = entry.arguments?.getString("id")?.toIntOrNull() ?: 0
            ListingDetailScreen(vm = vm, listingId = id, onBack = { nav.popBackStack() })
        }
    }
}

private fun switchTab(nav: NavController, route: String) {
    if (nav.currentDestination?.route == route) return
    nav.navigate(route) {
        popUpTo(nav.graph.startDestinationId) { saveState = true }
        launchSingleTop = true
        restoreState = true
    }
}
