package com.ecoshop.farmer

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import com.ecoshop.farmer.data.Network
import com.ecoshop.farmer.data.TokenStore
import com.ecoshop.farmer.ui.AppViewModel
import com.ecoshop.farmer.ui.FarmerApp
import com.ecoshop.farmer.ui.LoginScreen
import com.ecoshop.farmer.ui.theme.EcoShopTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Network.init(TokenStore(this))
        setContent {
            EcoShopTheme {
                Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    Root()
                }
            }
        }
    }
}

@Composable
private fun Root() {
    val vm: AppViewModel = viewModel()
    val session by vm.session.collectAsState()

    when {
        session.loading -> {
            Box(modifier = Modifier.fillMaxSize()) {
                CircularProgressIndicator(modifier = Modifier.align(Alignment.Center))
            }
        }
        session.user == null -> LoginScreen(onLogin = vm::login)
        else -> FarmerApp(vm)
    }
}
