// Kotlin 2.x moved the Compose compiler into its own Gradle plugin, so the
// compose plugin is versioned in lockstep with the Kotlin plugin below and the
// old composeOptions.kotlinCompilerExtensionVersion block is gone.
plugins {
    id("com.android.application") version "8.11.1" apply false
    id("org.jetbrains.kotlin.android") version "2.1.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.1.21" apply false
    id("org.jetbrains.kotlin.plugin.serialization") version "2.1.21" apply false
}
