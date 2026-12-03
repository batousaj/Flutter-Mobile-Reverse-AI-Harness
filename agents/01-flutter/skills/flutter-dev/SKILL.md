---
name: flutter-dev
description: Use when reading, explaining or changing Flutter/Dart application code. Covers how to learn a project's conventions first, the usual layering, state management, and how to verify a change.
---

# Flutter development

## 1. Learn the project before touching it
Read in this order and note what you find:
1. `CLAUDE.md`, `README.md` — project rules win over everything below.
2. `pubspec.yaml` — Flutter/Dart SDK constraint, state management (riverpod, bloc, provider, getx), router (go_router, auto_route), codegen (freezed, json_serializable, retrofit, build_runner).
3. `analysis_options.yaml` — lint rules your code must satisfy.
4. `lib/` top level — feature-first (`lib/features/<x>/{data,domain,application,presentation}`) or layer-first (`lib/{models,services,screens}`).
5. One existing feature end to end, to copy its shape.

## 2. Conventions to follow
- Put new code where the existing pattern puts it; shared code goes where the project keeps shared code.
- Use the same import style (`package:` vs relative) as the surrounding code.
- Generated files (`*.g.dart`, `*.freezed.dart`) are never edited by hand; change the source and run `dart run build_runner build --delete-conflicting-outputs`.
- User-facing strings, colours and spacing come from the project's string/theme files, not literals.
- Keep widgets small; logic belongs in controllers/notifiers/blocs, not in `build`.

## 3. Verify
- `dart format <files>` then `dart analyze <files or .>`; both must exit 0.
- If you changed behaviour, say which test file covers it (the unit-test agent will run it).

## 4. Report
Cite `path:line` for every statement about the code. If you could not verify something, put it in `open_questions` rather than guessing.
