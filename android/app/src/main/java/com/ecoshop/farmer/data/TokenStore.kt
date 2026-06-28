package com.ecoshop.farmer.data

import android.content.Context

/** Persists the JWT access/refresh tokens in SharedPreferences. */
class TokenStore(context: Context) {
    private val prefs = context.applicationContext
        .getSharedPreferences("ecoshop_farmer", Context.MODE_PRIVATE)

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

    private companion object {
        const val KEY_ACCESS = "access"
        const val KEY_REFRESH = "refresh"
    }
}
