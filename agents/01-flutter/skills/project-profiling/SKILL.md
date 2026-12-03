---
name: project-profiling
description: Use when asked to write a harness project profile for a Flutter app - reading its own config (pubspec, CI files, README/CLAUDE.md, flavors, dart-define files, codegen, integration tests) to find how it must be set up, checked, built and tested.
---

# Project profiling

Goal: a profile that lets other agents set up, check, build and test this project **without guessing**. Every value comes from a file in the project; cite it in `evidence` as `path:line`. If the project doesn't say, leave the field empty and add an `open_questions` entry, don't invent.

The Flutter version was already detected by the harness (given in the task). Don't re-decide it; only report a conflict if another file pins a different version.

## 1. Read, in this order
1. `CLAUDE.md`, `README.md`, `docs/` setup sections: build/test commands, rules, things never to touch.
2. `pubspec.yaml`: codegen (`build_runner`, `freezed`, `json_serializable`, `riverpod_generator`, `retrofit`) → setup needs `dart run build_runner build --delete-conflicting-outputs`; `flutter_gen`, `l10n` (`flutter: generate: true` → `flutter gen-l10n`).
3. CI files (`codemagic.yaml`, `bitbucket-pipelines.yml`, `.github/workflows/*`, `.gitlab-ci.yml`): the exact setup, analyze, test and build commands the team runs. Prefer these over generic defaults.
4. `analysis_options.yaml`: whether analyze should use `--fatal-infos`/`--fatal-warnings` (follow CI).
5. Flavors: `ios/Runner.xcodeproj/xcshareddata/xcschemes/*.xcscheme`, `android/app/build.gradle(.kts)` `productFlavors`, `lib/main_<flavor>.dart` entry points. Pick the development flavor (`dev`/`development`/`staging`) for local builds.
6. Dart defines: `config/*.json`, `.env*`, `--dart-define-from-file` in CI/README. Use the dev file. Never copy secret values into the profile, only file paths.
7. Environment variables CI or README require for local builds (e.g. `FLUTTER_XCODE_ARCHS`).
8. `integration_test/`: open **every** `*_test.dart` and read its header comments and setup (not just a grep). A test that signs in, calls a real backend, or needs BLE/camera/NFC hardware cannot pass on a simulator. Tests needing network, real sign-in, real hardware or profile mode on a physical phone go to `integration.exclude` with the reason.

## 2. Fill the profile
Command rules (other agents' permissions match on the command's first words):
- Every command starts with the executable: `flutter …` or `dart …`. Never prefix `VAR=value`, never `cd x && …`, never chain with `;`/`&&`.
- Environment variables go in `env`. `flutter build ios` runs `pod install` itself, so don't add it to `setup`.
- Keep this flag order so permissions match: `flutter build ios --simulator --debug …`, `flutter build apk --debug …`, `flutter test {file} -d {device} …`.
- No platform folder (`android/`, `ios/`) means no build for it: leave that build command empty.
- Leave `device` fields empty; the harness picks an available simulator itself.
- `setup`: commands in order, run from the project root after a fresh clone (`flutter pub get` first).
- `checks.format`, `checks.analyze`, `checks.unit_test`: as CI runs them.
- `integration.command`: template with `{file}` and `{device}`, including flavor and dart-define flags.
- `build.ios_simulator`, `build.android`: debug builds for a simulator/emulator with the dev flavor.
- `build.device` / `integration.device`: a device named in README/CI, else empty.
- `notes`: short rules other agents must respect (contractual strings, pinned packages, never change signing/bundle id, offline-first…), each from the project's own docs.
