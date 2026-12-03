---
name: flutter-integration-testing
description: Use when running or writing Flutter integration tests (integration_test package, flutter test integration_test/, flutter drive) on an iOS simulator, Android emulator or device.
---

# Flutter integration testing

## 1. Find the tests and their requirements
- Tests live in `integration_test/*_test.dart`; read each one's header comments.
- Check the project profile and README/CLAUDE.md for: `--flavor`, `--dart-define-from-file`, required device, tests that need network, real hardware or profile mode.
- Tests that need profile mode on a physical phone (performance), real credentials or real hardware go to `excluded` with the reason; don't run them on a simulator.

## 2. Pick a device
```bash
flutter devices                      # what Flutter can see
xcrun simctl list devices available  # iOS simulators
xcrun simctl boot "<name or udid>"   # if none is booted
open -a Simulator
```
Use the device named in the profile if it exists; otherwise the first booted iPhone simulator. Report name, id and kind.

## 3. Run one file at a time
```bash
flutter test integration_test/<file>.dart -d <device-id> [--flavor <f>] [--dart-define-from-file=<cfg>] --reporter expanded
```
- The first run builds the app (several minutes); later runs reuse the build.
- Record exit code and duration for each file.
- `status`: `passed` (exit 0), `failed` (non-zero after the app ran), `not_run` (build/launch failed — category `environment`).

## 4. Diagnose
Read the failing test and the widget/code it drives. Typical causes:
- finder not found → UI text/key changed (`outdated_test`) or screen not reached (`bug_in_code`);
- timeout/pumpAndSettle hang → infinite animation or a real network call;
- build failure → signing, pods, codegen, flavor config (`environment`).
Cite `path:line` evidence.

## 5. Writing integration tests
- Start from `IntegrationTestWidgetsFlutterBinding.ensureInitialized()`.
- Drive the real app entry with test overrides for anything external (network, BLE, auth).
- Assert on what the user sees; keep each test independent of the others' state.
