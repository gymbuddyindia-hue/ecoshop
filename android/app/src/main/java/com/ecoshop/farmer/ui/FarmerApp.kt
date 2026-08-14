package com.ecoshop.farmer.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.ecoshop.farmer.ui.customer.CartScreen
import com.ecoshop.farmer.ui.customer.CheckoutScreen
import com.ecoshop.farmer.ui.customer.CustomerOrdersScreen
import com.ecoshop.farmer.ui.customer.CustomerViewModel
import com.ecoshop.farmer.ui.customer.SectionListingsScreen
import com.ecoshop.farmer.ui.customer.ShopScreen

/**
 * Navigation for a signed-in farmer, who both sells and buys.
 *
 * The selling side (listings, deliveries) and the buying side (shop, cart,
 * purchases) are the same screens a customer sees, so there is one shop to
 * maintain rather than two. Selling opens first: that is the job a farmer came
 * to the app to do, and the shop is there when they want it.
 */
@Composable
fun FarmerApp(vm: AppViewModel) {
    val nav = rememberNavController()
    val cvm: CustomerViewModel = viewModel()
    val cart by cvm.cart.collectAsState()

    NavHost(navController = nav, startDestination = "listings") {
        // --- Selling ---
        composable("listings") {
            ListingsScreen(
                vm = vm,
                onAddNew = { nav.navigate("new") },
                onOpen = { id -> nav.navigate("listing/$id") },
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
                cartCount = cart.size,
            )
        }
        composable("deliveries") {
            OrdersScreen(
                vm = vm,
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
                cartCount = cart.size,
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

        // --- Buying ---
        composable("shop") {
            ShopScreen(
                cvm = cvm,
                onOpenSection = { slug -> nav.navigate("section/$slug") },
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
                isFarmer = true,
            )
        }
        composable("cart") {
            CartScreen(
                cvm = cvm,
                onCheckout = { nav.navigate("checkout") },
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
                isFarmer = true,
            )
        }
        composable("purchases") {
            CustomerOrdersScreen(
                cvm = cvm,
                onLogout = { vm.logout() },
                onTab = { switchTab(nav, it) },
                isFarmer = true,
            )
        }
        composable("section/{slug}") { entry ->
            SectionListingsScreen(
                cvm = cvm,
                slug = entry.arguments?.getString("slug") ?: "",
                onBack = { nav.popBackStack() },
            )
        }
        composable("checkout") {
            CheckoutScreen(
                cvm = cvm,
                onPlaced = { nav.navigate("purchases") { popUpTo("listings") } },
                onBack = { nav.popBackStack() },
            )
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
