---
name: flutter-unit-testing
description: Use when running, diagnosing or writing Flutter unit and widget tests (flutter test, package:test, flutter_test, mocktail/mockito, Riverpod/Bloc tests).
---

# Flutter unit & widget testing

## 1. Run the suite so the output stays readable
A full suite prints thousands of lines. Run it once like this:

```bash
flutter test --reporter failures-only --file-reporter json:build/harness/unit.json
```

- The console shows only failures.
- `build/harness/unit.json` holds every event (one JSON object per line). Totals come from it:
  `testDone` events with `"hidden": false` → count by `result` (`success`, `failure`, `error`) and `skipped: true`.
- A single file: `flutter test test/path/x_test.dart`; a single test: add `--plain-name "part of the name"`.
- If the project needs generated code (`*.g.dart` missing), report it as `environment`; don't patch around it.

## 2. Diagnose each failure
For every failing test:
1. Read the test and the code under test.
2. Classify:
   - `bug_in_code` — the test's expectation matches the spec/intent, the code is wrong.
   - `outdated_test` — behaviour changed on purpose; the test wasn't updated.
   - `flaky` — passes on re-run, depends on time, order, randomness or real timers. Re-run that one test once to tell.
   - `environment` — missing codegen, SDK mismatch, missing fixture, platform channel not mocked.
3. Cite evidence as `path:line` for both test and code.

## 3. Writing tests
- Mirror `lib/` under `test/` (`lib/a/b.dart` → `test/a/b_test.dart`).
- Reuse the project's fakes/helpers in `test/support` or `test/helpers` before writing new ones.
- Name tests as sentences describing behaviour.
- One behaviour per test; arrange / act / assert.
- Widget tests: `pumpWidget` inside the app's provider scope/theme; prefer `find.byKey`/`find.text`; `pumpAndSettle` only when no infinite animation runs.
- Never hit network, real time or real files: use fakes and temp dirs.
- Run every test you write and report `passes` honestly.
