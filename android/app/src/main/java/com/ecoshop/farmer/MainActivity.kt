package com.ecoshop.farmer

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.ecoshop.farmer.data.Network
import com.ecoshop.farmer.data.TokenStore
import com.ecoshop.farmer.ui.AppViewModel
import com.ecoshop.farmer.ui.FarmerApp
import com.ecoshop.farmer.ui.LoginScreen
import com.ecoshop.farmer.ui.SignupScreen
import com.ecoshop.farmer.ui.customer.CustomerApp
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
    var showSignup by remember { mutableStateOf(false) }

    when {
        session.loading -> {
            Box(modifier = Modifier.fillMaxSize()) {
                CircularProgressIndicator(modifier = Modifier.align(Alignment.Center))
            }
        }
        session.user == null -> {
            if (showSignup) {
                SignupScreen(onSignup = vm::signup, onBackToLogin = { showSignup = false })
            } else {
                LoginScreen(onLogin = vm::login, onSignup = { showSignup = true })
            }
        }
        session.user?.role == "customer" -> CustomerApp(vm)
        session.user?.role == "farmer" -> FarmerApp(vm)
        else -> ControllerNotice(onSignOut = vm::logout)
    }
}

@Composable
private fun ControllerNotice(onSignOut: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = androidx.compose.foundation.layout.Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            "Controllers manage Eco-Shop from the web dashboard, not this app.",
            textAlign = TextAlign.Center,
        )
        Button(onClick = onSignOut, modifier = Modifier.padding(top = 16.dp)) {
            Text("Sign out")
        }
    }
}
