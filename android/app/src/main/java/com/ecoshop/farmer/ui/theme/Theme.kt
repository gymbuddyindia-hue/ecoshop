package com.ecoshop.farmer.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Agriculture green, matching the dashboard's direction.
private val Green = Color(0xFF2E7D4F)
private val GreenDark = Color(0xFF1F5C3A)
private val GreenSoft = Color(0xFFE3F0E8)

private val EcoColors = lightColorScheme(
    primary = Green,
    onPrimary = Color.White,
    primaryContainer = GreenSoft,
    onPrimaryContainer = GreenDark,
    secondary = GreenDark,
    background = Color(0xFFF8FAF8),
    surface = Color.White,
    onSurface = Color(0xFF1B2A20),
)

@Composable
fun EcoShopTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = EcoColors,
        content = content,
    )
}
