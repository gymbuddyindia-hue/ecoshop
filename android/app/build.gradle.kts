import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

// Release signing is read from keystore.properties at the repo root (git-ignored).
// Copy keystore.properties.example, fill it in, and place your .jks alongside.
// Without it, the release build stays unsigned (fine for local test builds).
val keystorePropsFile = rootProject.file("keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) FileInputStream(keystorePropsFile).use { load(it) }
}
val hasReleaseKeystore = keystorePropsFile.exists()

// The API base URL is overridable per build: pass -PapiBaseUrl=https://... (or set
// apiBaseUrl in gradle.properties / local.properties) to point at your backend.
fun apiBaseUrl(default: String): String =
    (project.findProperty("apiBaseUrl") as String?) ?: default

android {
    namespace = "com.ecoshop.farmer"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.ecoshop.farmer"
        minSdk = 24
        // Google Play requires new apps and updates to target a recent API
        // level (36 from 31 August 2026). Raising this is not optional if we
        // want to keep shipping updates.
        targetSdk = 36
        versionCode = 4
        versionName = "0.4"
    }

    signingConfigs {
        if (hasReleaseKeystore) {
            create("release") {
                storeFile = file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            // Points at the dev backend over a USB adb-reverse tunnel (router
            // blocks device-to-device Wi-Fi traffic). Use 10.0.2.2 for the emulator.
            // Override with -PapiBaseUrl=... when testing against a staging server.
            buildConfigField(
                "String", "API_BASE_URL",
                "\"${apiBaseUrl("http://127.0.0.1:8000/")}\"",
            )
        }
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
            if (hasReleaseKeystore) signingConfig = signingConfigs.getByName("release")
            // MUST be overridden for a real release: -PapiBaseUrl=https://your-backend/
            // The placeholder is intentionally invalid so an unconfigured release fails
            // fast instead of silently pointing at the emulator loopback.
            buildConfigField(
                "String", "API_BASE_URL",
                "\"${apiBaseUrl("https://set-apiBaseUrl-for-release.invalid/")}\"",
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.3")
    implementation("androidx.activity:activity-compose:1.9.0")

    implementation(platform("androidx.compose:compose-bom:2025.06.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.navigation:navigation-compose:2.7.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("io.coil-kt:coil-compose:2.7.0")
    // QR generation for the department-UPI payment code shown at delivery.
    implementation("com.google.zxing:core:3.5.3")
    // Keystore-backed encrypted SharedPreferences for the JWT tokens.
    implementation("androidx.security:security-crypto:1.1.0-alpha06")

    // Networking + JSON
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.6.3")
    implementation("com.jakewharton.retrofit:retrofit2-kotlinx-serialization-converter:1.0.0")

    debugImplementation("androidx.compose.ui:ui-tooling")
}
