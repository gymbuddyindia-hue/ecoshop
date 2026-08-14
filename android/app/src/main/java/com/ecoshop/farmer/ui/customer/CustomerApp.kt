package com.ecoshop.farmer.ui.customer

import androidx.compose.runtime.Composable
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.ecoshop.farmer.ui.AppViewModel

@Composable
fun CustomerApp(app: AppViewModel) {
    val nav = rememberNavController()
    val cvm: CustomerViewModel = viewModel()

    NavHost(navController = nav, startDestination = "shop") {
        composable("shop") {
            ShopScreen(
                cvm = cvm,
                onOpenSection = { slug -> nav.navigate("section/$slug") },
                onLogout = { app.logout() },
                onTab = { switchTab(nav, it) },
            )
        }
        composable("cart") {
            CartScreen(
                cvm = cvm,
                onCheckout = { nav.navigate("checkout") },
                onLogout = { app.logout() },
                onTab = { switchTab(nav, it) },
            )
        }
        composable("purchases") {
            CustomerOrdersScreen(
                cvm = cvm,
                onLogout = { app.logout() },
                onTab = { switchTab(nav, it) },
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
                onPlaced = {
                    nav.navigate("purchases") { popUpTo("shop") }
                },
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
