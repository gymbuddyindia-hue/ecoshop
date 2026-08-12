package com.ecoshop.farmer.ui

import android.content.Context
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.AddAPhoto
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.ecoshop.farmer.data.Listing
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

const val MAX_PHOTOS = 5

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ListingDetailScreen(vm: AppViewModel, listingId: Int, onBack: () -> Unit) {
    val state by vm.listings.collectAsState()
    val listing = state.items.firstOrNull { it.id == listingId }

    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var uploading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) { if (listing == null) vm.refreshListings() }

    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia(),
    ) { uri: Uri? ->
        if (uri != null) {
            error = null
            uploading = true
            scope.launch {
                val part = buildImagePart(context, uri)
                val result = if (part != null) {
                    vm.addPhoto(listingId, part)
                } else {
                    Result.failure(IllegalStateException("Could not read that image."))
                }
                uploading = false
                result.onFailure { error = it.message ?: "Upload failed." }
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(listing?.item_name ?: "Listing") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { padding ->
        if (listing == null) {
            Box(Modifier.fillMaxSize().padding(padding)) {
                CircularProgressIndicator(Modifier.align(Alignment.Center))
            }
            return@Scaffold
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            val price = listing.approved_price ?: listing.proposed_price
            val priceLabel = if (listing.approved_price != null) "Selling at" else "Proposed"
            Text("$priceLabel Rs $price", style = MaterialTheme.typography.titleMedium)
            Text(
                "Stock ${listing.stock_qty ?: "-"} ${listing.unit_name}  -  ${listing.status.replace('_', ' ')}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            if (listing.description.isNotBlank()) {
                Text("Description", style = MaterialTheme.typography.titleSmall)
                Text(listing.description, style = MaterialTheme.typography.bodyMedium)
            }

            val isLive = listing.status == "live"
            val isOwn = listing.seller == vm.currentUserId()
            val pendingPhotos = listing.photos.count { !it.is_approved }

            Spacer(Modifier.height(4.dp))
            Text("Photos (${listing.photos.size}/$MAX_PHOTOS)", style = MaterialTheme.typography.titleSmall)
            if (pendingPhotos > 0) {
                Text(
                    "$pendingPhotos photo${if (pendingPhotos == 1) "" else "s"} awaiting office verification. They go live once approved.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary,
                )
            }

            if (listing.photos.isEmpty()) {
                Text(
                    "No photos yet. Add up to $MAX_PHOTOS clear photos so buyers can see your produce.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            } else {
                LazyRow(
                    contentPadding = PaddingValues(vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    items(listing.photos) { photo ->
                        Box {
                            AsyncImage(
                                model = photo.image,
                                contentDescription = null,
                                contentScale = ContentScale.Crop,
                                modifier = Modifier
                                    .size(110.dp)
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(MaterialTheme.colorScheme.surfaceVariant),
                            )
                            if (!photo.is_approved) {
                                Text(
                                    "Pending",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onPrimary,
                                    modifier = Modifier
                                        .align(Alignment.BottomStart)
                                        .padding(6.dp)
                                        .clip(RoundedCornerShape(6.dp))
                                        .background(MaterialTheme.colorScheme.primary)
                                        .padding(horizontal = 6.dp, vertical = 2.dp),
                                )
                            }
                        }
                    }
                }
            }

            error?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }

            if (isOwn && isLive) {
                Text(
                    "This listing is already live. A new photo is sent to the office for verification and appears to buyers once approved.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            if (isOwn) {
                Button(
                    onClick = {
                        picker.launch(
                            PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
                        )
                    },
                    enabled = !uploading && listing.photos.size < MAX_PHOTOS,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    if (uploading) {
                        CircularProgressIndicator(modifier = Modifier.height(20.dp))
                    } else {
                        Icon(Icons.Default.AddAPhoto, contentDescription = null)
                        Text(
                            if (listing.photos.size >= MAX_PHOTOS) "Photo limit reached" else "  Add photo",
                        )
                    }
                }
            }
        }
    }
}

private fun buildImagePart(context: Context, uri: Uri): MultipartBody.Part? = try {
    val resolver = context.contentResolver
    val bytes = resolver.openInputStream(uri)?.use { it.readBytes() }
    if (bytes == null) {
        null
    } else {
        val type = resolver.getType(uri) ?: "image/jpeg"
        val ext = when {
            type.contains("png") -> "png"
            type.contains("webp") -> "webp"
            else -> "jpg"
        }
        val body = bytes.toRequestBody(type.toMediaTypeOrNull(), 0, bytes.size)
        MultipartBody.Part.createFormData("image", "photo.$ext", body)
    }
} catch (e: Exception) {
    null
}
