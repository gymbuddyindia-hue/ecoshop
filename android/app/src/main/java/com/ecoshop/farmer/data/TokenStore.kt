package com.ecoshop.farmer.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Persists the JWT access/refresh tokens in Keystore-backed encrypted
 * SharedPreferences, so tokens are not readable from a device backup or a
 * compromised filesystem. Falls back to plain SharedPreferences on the rare
 * device where the Keystore is broken (login still works; tokens are then only
 * as protected as app-private storage). Tokens saved by older app versions in
 * the plain store are migrated once and wiped.
 */
class TokenStore(context: Context) {
    private val appContext = context.applicationContext
    private val prefs: SharedPreferences = createPrefs(appContext)

    init {
        migrateFromPlainPrefs()
    }

    var access: String?
        get() = prefs.getString(KEY_ACCESS, null)
        set(value) = prefs.edit().putString(KEY_ACCESS, value).apply()

    val refresh: String?
        get() = prefs.getString(KEY_REFRESH, null)

    val isLoggedIn: Boolean
        get() = access != null

    fun save(access: String, refresh: String?) {
        prefs.edit().apply {
            putString(KEY_ACCESS, access)
            if (refresh != null) putString(KEY_REFRESH, refresh)
            apply()
        }
    }

    fun clear() {
        prefs.edit().remove(KEY_ACCESS).remove(KEY_REFRESH).apply()
    }

    private fun createPrefs(context: Context): SharedPreferences = try {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        EncryptedSharedPreferences.create(
            context,
            SECURE_PREFS_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        )
    } catch (e: Exception) {
        context.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)
    }

    /** One-time move of tokens saved by older versions in the plain store. */
    private fun migrateFromPlainPrefs() {
        val legacy = appContext.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)
        if (prefs === legacy) return // fallback in play; nothing to migrate
        val oldAccess = legacy.getString(KEY_ACCESS, null) ?: return
        if (access == null) {
            save(oldAccess, legacy.getString(KEY_REFRESH, null))
        }
        legacy.edit().clear().apply()
    }

    private companion object {
        const val SECURE_PREFS_NAME = "ecoshop_secure"
        const val LEGACY_PREFS_NAME = "ecoshop_farmer"
        const val KEY_ACCESS = "access"
        const val KEY_REFRESH = "refresh"
    }
}
