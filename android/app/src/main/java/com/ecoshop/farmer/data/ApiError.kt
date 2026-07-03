package com.ecoshop.farmer.data

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.HttpException
import java.io.IOException

private val errorJson = Json { ignoreUnknownKeys = true }

/**
 * Turns an API failure into a message worth showing a user: the backend's own
 * validation text where available, a network hint on connection issues, else a
 * generic fallback. Never surfaces raw "HTTP 400 Bad Request".
 */
fun Throwable.userMessage(): String = when (this) {
    is HttpException -> parseHttpError(this) ?: "Something went wrong (${code()})."
    is IOException -> "Cannot reach the server. Check your connection and try again."
    else -> message ?: "Something went wrong."
}

private fun parseHttpError(e: HttpException): String? {
    val body = try {
        e.response()?.errorBody()?.string()
    } catch (ex: Exception) {
        null
    } ?: return null

    return try {
        when (val root = errorJson.parseToJsonElement(body)) {
            // {"detail": "..."} or {"field": ["message", ...]} or {"field": "message"}
            is JsonObject -> (root["detail"] as? JsonPrimitive)?.contentOrNull()
                ?: root.values.firstNotNullOfOrNull { value ->
                    when (value) {
                        is JsonArray -> (value.firstOrNull() as? JsonPrimitive)?.contentOrNull()
                        is JsonPrimitive -> value.contentOrNull()
                        else -> null
                    }
                }
            // Non-field errors come back as a top-level list, e.g. ["We do not deliver..."]
            is JsonArray -> (root.firstOrNull() as? JsonPrimitive)?.contentOrNull()
            else -> null
        }
    } catch (ex: Exception) {
        null
    }
}

private fun JsonPrimitive.contentOrNull(): String? =
    if (isString) content else null
