---
name: simulator-build
description: Use when building a Flutter app for an iOS simulator or Android emulator, installing and launching it, and capturing screenshots (flutter build ios --simulator, flutter build apk, xcrun simctl, adb).
---

# Simulator build, launch and screenshot

## 1. Read the build requirements
- Project profile (`build`, `integration`, `notes`), README/CLAUDE.md: `--flavor`, `--target lib/main_<flavor>.dart`, `--dart-define-from-file`.
- If generated files (`*.g.dart`) are missing, the setup step was skipped: report the build as `not_run` with category `environment`; don't try to fix it.

## 2. Pick a device
```bash
xcrun simctl list devices available     # iOS simulators
xcrun simctl boot "<name or udid>"      # if none booted (an "already booted" error is fine)
open -a Simulator
flutter devices                         # confirm Flutter sees it
```
Use the device named in the profile if it exists, otherwise the first available iPhone. Use Android (`adb devices`) only if no iOS simulator is available.

## 3. Build (record command, exit code, duration)
iOS simulator:
```bash
flutter build ios --simulator --debug [--flavor <f>] [-t lib/main_<f>.dart] [--dart-define-from-file=<cfg>]
# output: build/ios/iphonesimulator/<Runner or flavor>.app
```
Android emulator:
```bash
flutter build apk --debug [--flavor <f>] [-t ...] [--dart-define-from-file=<cfg>]
# output: build/app/outputs/flutter-apk/app-<flavor>-debug.apk
```
The first iOS build takes several minutes. If it fails, quote the first real error line (not the last summary line) and classify: `signing`, `pods`, `codegen`, `flavor_config`, `dart_compile`, `other`.

## 4. Install, launch, screenshot
Use paths relative to your working directory only: install the app **you just built** (`build/...`), and save screenshots under `build/harness/screens/`. An `.app` or `.apk` anywhere else is someone else's build.

iOS:
```bash
xcrun simctl install booted build/ios/iphonesimulator/<App>.app
xcrun simctl launch booted <bundle id>          # bundle id: PRODUCT_BUNDLE_IDENTIFIER in ios/Runner.xcodeproj/project.pbxproj for the flavor
sleep 8
mkdir -p build/harness/screens
xcrun simctl io booted screenshot build/harness/screens/launch.png
```
Android:
```bash
adb install -r <apk>
adb shell am start -n <applicationId>/.MainActivity
sleep 8
adb exec-out screencap -p > build/harness/screens/launch.png
```
Open the screenshot with `Read` and describe what is actually visible; tie it to a screen in the inventory (splash, login, home…). You cannot tap through the app, so only the launch screen is captured; say so.

## 5. Report
`build`: platform, device, command, exit_code, duration_sec, status (`passed`/`failed`/`not_run`), error, artifact path, screenshots with what each shows.
