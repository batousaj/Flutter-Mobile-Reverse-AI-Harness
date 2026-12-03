---
name: requirement-analysis
description: Use when analysing a requirement, user story, spec or WBS item for a mobile app - breaking it into testable acceptance criteria, finding ambiguities, and tracing each criterion to the code.
---

# Requirement analysis

## 1. Break the requirement down
- One requirement = one observable behaviour or one quality constraint (performance, security, offline, accessibility).
- Keep the source id (e.g. `M-010.01`, `NFR 8.2`); if there is none, number them `R1`, `R2`…
- Classify `functional` / `non_functional` and priority (`must/should/could`, from words like "must", "shall", "should", "may"; otherwise `unknown`).

## 2. Write acceptance criteria (Given / When / Then)
- Given = starting state, When = one user action or event, Then = observable result.
- Cover the happy path, at least one error path, and edge cases (empty, offline, permission denied, very large data).
- Each `then` must be checkable by a test or a person; avoid "works correctly", "is fast" — give the number.

## 3. Find ambiguities
Ask about anything a developer would have to guess: undefined terms, missing limits, missing error behaviour, conflicting statements, unstated roles/permissions. Explain why each one matters.

## 4. Trace to the code
For each requirement:
1. Search for the screen/feature by its domain words (`Grep` on names, strings files, routes).
2. Read the relevant controller/service and the UI.
3. Decide `implemented` / `partial` / `missing`, citing `path:line`. If you couldn't find it with reasonable searching, say `unknown`, not `missing`.
4. Look for existing tests covering it (`test/`, `integration_test/`); propose `test_scenarios` with the right level (unit for logic, widget for one screen, integration for a flow across screens, manual for hardware).

## 5. Work breakdown structure (WBS)
- Top level = one phase or epic per feature group (`1`, `2`…); children = work packages a developer can pick up (`1.1`, `1.2`…). Use `parent_id` to link them; top-level items have `parent_id: null`.
- Every work package lists the `requirement_ids` it delivers; every requirement appears in at least one package.
- `deliverable` = what exists when it's done (a screen, an API integration, a test suite), not an activity.
- `status`: `done` when the code already implements it (same evidence as step 4), `partial`, `todo`, or `unknown`.
- `effort_days`: remaining person-days for a work package; `null` for parents (they sum their children) or when you can't estimate.
