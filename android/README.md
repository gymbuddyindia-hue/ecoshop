# EcoShop Farmer (Android)

Native Android app for farmers (Kotlin + Jetpack Compose). The seller side of
EcoShop. Talks to the Django backend's REST API.

## Requirements

- JDK 17
- Android SDK (platform-tools, platform android-34, build-tools 34.0.0)
- An emulator or a physical device (Android 7.0 / API 24 or newer)

`local.properties` must point at your SDK, e.g. `sdk.dir=C\:\\Android\\Sdk`
(not committed; create it locally).

## Build

```bash
cd android
./gradlew assembleDebug        # gradlew.bat on Windows
```

The debug APK is written to `app/build/outputs/apk/debug/app-debug.apk`.

## Run

- **Emulator (Android Studio):** open the `android/` folder, let it sync, press Run.
- **Physical phone:** enable USB debugging, then
  `adb install app/build/outputs/apk/debug/app-debug.apk`.

## Backend URL

The debug build points at `http://10.0.2.2:8000/` (the host machine as seen from
the Android emulator). For a physical device on the same network, change
`API_BASE_URL` in `app/build.gradle.kts` to your computer's LAN IP, and make sure
the backend runs with `python manage.py runserver 0.0.0.0:8000`.

## Stack

- Kotlin 1.9, AGP 8.5, Gradle 8.7, Compose BOM 2024.06
- Retrofit + OkHttp + kotlinx.serialization for the API
- Navigation Compose
