package com.ecoshop.farmer.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import com.ecoshop.farmer.data.CatalogueItem
import com.ecoshop.farmer.data.PriceHint
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NewListingScreen(vm: AppViewModel, onDone: () -> Unit, onCancel: () -> Unit) {
    var items by remember { mutableStateOf<List<CatalogueItem>>(emptyList()) }
    var loadError by remember { mutableStateOf<String?>(null) }
    var expanded by remember { mutableStateOf(false) }
    var selected by remember { mutableStateOf<CatalogueItem?>(null) }
    var price by remember { mutableStateOf("") }
    var stock by remember { mutableStateOf("") }
    var description by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    var hint by remember { mutableStateOf<PriceHint?>(null) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        vm.loadFarmerItems()
            .onSuccess { items = it }
            .onFailure { loadError = it.message ?: "Could not load items." }
    }

    // Fetch a price suggestion whenever the chosen item changes.
    LaunchedEffect(selected?.id) {
        hint = selected?.let { vm.priceHint(it.id) }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("New listing") },
                navigationIcon = {
                    IconButton(onClick = onCancel) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text(
                "List your produce. A controller will review it and set the final price before it goes live.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            ExposedDropdownMenuBox(
                expanded = expanded,
                onExpandedChange = { expanded = it },
            ) {
                OutlinedTextField(
                    value = selected?.let { "${it.name_en} (${it.default_unit_name})" } ?: "",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Item") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                    modifier = Modifier.menuAnchor().fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                    items.forEach { item ->
                        DropdownMenuItem(
                            text = { Text("${item.name_en}  -  sold in ${item.default_unit_name}") },
                            onClick = {
                                selected = item
                                expanded = false
                            },
                        )
                    }
                }
            }

            val unit = selected?.default_unit_name ?: "unit"
            if (selected != null) {
                Text(
                    "This item is sold by $unit (the department's standard unit).",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            OutlinedTextField(
                value = price,
                onValueChange = { price = it },
                label = { Text("Proposed price (Rs per $unit)") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                modifier = Modifier.fillMaxWidth(),
            )

            PriceHintRow(hint = hint, onUse = { price = it })

            OutlinedTextField(
                value = stock,
                onValueChange = { stock = it },
                label = { Text("Stock quantity (in $unit)") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                modifier = Modifier.fillMaxWidth(),
            )

            OutlinedTextField(
                value = description,
                onValueChange = { description = it },
                label = { Text("Description (optional)") },
                placeholder = { Text("e.g. Sold in a 500 ml glass bottle. Raw forest honey.") },
                minLines = 2,
                maxLines = 5,
                modifier = Modifier.fillMaxWidth(),
            )
            Text(
                "Add anything a buyer should know: how it is packed or delivered (bottle, jug, bunch), variety, or freshness.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            (error ?: loadError)?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }

            Spacer(Modifier.height(4.dp))
            Button(
                onClick = {
                    val item = selected ?: return@Button
                    error = null
                    busy = true
                    scope.launch {
                        val result = vm.createListing(item.id, item.default_unit, price.trim(), stock.trim(), description.trim())
                        busy = false
                        if (result.isSuccess) {
                            onDone()
                        } else {
                            error = result.exceptionOrNull()?.message ?: "Could not create the listing."
                        }
                    }
                },
                enabled = !busy && selected != null && price.isNotBlank() && stock.isNotBlank(),
                modifier = Modifier.fillMaxWidth(),
            ) {
                if (busy) {
                    CircularProgressIndicator(modifier = Modifier.height(20.dp))
                } else {
                    Text("Submit for approval")
                }
            }
        }
    }
}

private fun money(value: Double): String = "Rs " + String.format("%.2f", value)

@Composable
private fun PriceHintRow(hint: PriceHint?, onUse: (String) -> Unit) {
    val suggested = hint?.suggested_price ?: return

    Column {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Text(
                "Suggested price",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(0.dp))
            Text(
                "   ${money(suggested)}",
                modifier = Modifier
                    .clip(RoundedCornerShape(999.dp))
                    .background(MaterialTheme.colorScheme.primaryContainer)
                    .clickable { onUse(String.format("%.2f", suggested)) }
                    .padding(horizontal = 12.dp, vertical = 5.dp),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onPrimaryContainer,
            )
            Text(
                "  tap to use",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(start = 8.dp),
            )
        }
        val details = buildList {
            hint.market_avg_price?.let { add("Others sell at ${money(it)}") }
            hint.department_price?.let { add("Department price ${money(it)}") }
        }
        if (details.isNotEmpty()) {
            Spacer(Modifier.height(4.dp))
            Text(
                details.joinToString("  -  "),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
