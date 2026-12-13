# AirOS Android v2 (development)

This is a native Android prototype for camera-based, touchless interaction.

## Current prototype features

- CameraX front-camera preview and frame analysis.
- On-device MediaPipe Hand Landmarker model.
- Index-finger position as a visual cursor.
- Thumb/index pinch edge detection for an Air Tap.
- Open-palm movement detection for a swipe gesture.
- Android AccessibilityService gesture dispatch for taps and swipes.
- Optional system-wide cursor overlay.

## Build

GitHub Actions workflow: `.github/workflows/android-apk.yml`

The workflow downloads the official MediaPipe hand-landmarker task asset, builds the debug APK with JDK 17 and Gradle 8.9, and uploads `app-debug.apk` as the `AirOS-Android-v2-debug` artifact.

## First-run setup on a test phone

1. Install the debug APK.
2. Open AirOS and grant camera permission.
3. In Android Settings, enable **AirOS Gesture Control** under Accessibility.
4. Grant **Display over other apps** permission to show the cursor.
5. Keep AirOS open during this prototype test. Show one hand to the front camera.
6. Move the index finger to move the cursor, pinch thumb and index finger to tap, and move an open palm deliberately to trigger a swipe.

## Important prototype limitations

- This is an experimental prototype, not a production-ready release.
- Camera analysis is currently tied to the app activity lifecycle. Leaving AirOS or locking the phone stops camera analysis; system-wide gesture control in other apps therefore requires a dedicated, user-started camera foreground service and additional Android-version/OEM testing.
- Drag-and-drop, scroll-specific gestures, calibration, smoothing, camera-background behavior, and battery/thermal tuning are not complete.
- Accessibility permission is powerful. The user must explicitly enable the service in Android Settings. AirOS does not bypass Android permission controls.
- Gesture coordinate mapping and thresholds must be calibrated on the target device, including the Realme RMX3761 running Android 15.

## Safety and privacy

Hand landmarks are processed on-device. The prototype does not upload camera frames to a server. Keep the camera indicator visible and stop AirOS when gesture control is not needed.
