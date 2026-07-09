package com.ecoshop.farmer.ui

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.ecoshop.farmer.data.DepartmentUpi
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import java.net.URLEncoder

/**
 * Builds the standard UPI deep-link the customer's UPI app understands.
 * The payee is ALWAYS the department (all money goes to the department first;
 * the farmer's share is settled from the ledger afterwards).
 */
internal fun buildUpiUri(upi: DepartmentUpi, amount: String, orderId: Int): String {
    fun enc(v: String) = URLEncoder.encode(v, "UTF-8")
    val name = upi.payee_name.ifBlank { "Eco-Shop Makkaraparamba" }
    return "upi://pay?pa=${enc(upi.vpa)}&pn=${enc(name)}" +
        "&am=${enc(amount)}&cu=INR&tn=${enc("Eco-Shop order #$orderId")}"
}

private fun qrBitmap(content: String, sizePx: Int = 720): Bitmap {
    val hints = mapOf(EncodeHintType.MARGIN to 1)
    val matrix = QRCodeWriter().encode(content, BarcodeFormat.QR_CODE, sizePx, sizePx, hints)
    val pixels = IntArray(sizePx * sizePx)
    for (y in 0 until sizePx) {
        for (x in 0 until sizePx) {
            pixels[y * sizePx + x] =
                if (matrix.get(x, y)) android.graphics.Color.BLACK else android.graphics.Color.WHITE
        }
    }
    return Bitmap.createBitmap(pixels, sizePx, sizePx, Bitmap.Config.RGB_565)
}

/** Full-screen dialog with the department's UPI QR for one fulfilment. */
@Composable
fun UpiQrDialog(upi: DepartmentUpi, amount: String, orderId: Int, onDismiss: () -> Unit) {
    val bitmap = remember(upi.vpa, amount, orderId) {
        qrBitmap(buildUpiUri(upi, amount, orderId))
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { TextButton(onClick = onDismiss) { Text("Done") } },
        title = { Text("Department UPI - Rs $amount") },
        text = {
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                Image(
                    bitmap = bitmap.asImageBitmap(),
                    contentDescription = "UPI payment QR",
                    modifier = Modifier
                        .size(240.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(Color.White)
                        .padding(8.dp),
                )
                Spacer(Modifier.height(12.dp))
                Text(upi.vpa, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Text(
                    "Ask the customer to scan and pay Rs $amount for order #$orderId. " +
                        "The money goes to the department; your share is settled by the office.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        },
    )
}
