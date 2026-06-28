package com.ecoshop.farmer.ui

import androidx.compose.runtime.Composable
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
                onLogout = { vm.logout() },
            )
        }
        composable("new") {
            NewListingScreen(
                vm = vm,
                onDone = { nav.popBackStack() },
                onCancel = { nav.popBackStack() },
            )
        }
    }
}
