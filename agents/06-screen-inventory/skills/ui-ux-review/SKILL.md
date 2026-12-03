---
name: ui-ux-review
description: Use when describing or reviewing the UI and UX of Flutter screens from code - layout, UI states (loading/empty/error/offline), navigation flow, consistency with the design system, accessibility and platform conventions.
---

# UI/UX review from code

You review what the code will render, not a mock-up. Describe first, judge second, and keep each note tied to `path:line`.

## 1. Describe each screen
- Main layout: app bar, body structure (list, grid, form, tabs, player…), primary action (FAB, bottom button).
- Main components: reusable widgets from the project's design system vs. one-off widgets.

## 2. UI states (most common gaps)
For each screen check which states the code handles: `loading`, `empty`, `error`, `offline`, `success`, `permission_denied`, `unauthenticated`. Look at `AsyncValue.when`, `BlocBuilder` state branches, `FutureBuilder/StreamBuilder` `connectionState`/`hasError`, `if (list.isEmpty)`. A state that the data source can produce but the UI never renders is a finding.

## 3. UX heuristics (report only what the code shows)
- **Navigation**: back behaviour (`WillPopScope`/`PopScope`), deep links, dead ends, a screen reachable only one way.
- **Feedback**: actions without loading indicator or result message; destructive actions without confirmation.
- **Forms**: validation messages, keyboard type, `textInputAction`, submit disabled while invalid/loading.
- **Consistency**: hard-coded colours, font sizes, paddings or strings instead of the theme / strings / l10n files.
- **Accessibility**: `Semantics`/`semanticLabel`/`tooltip` on icon-only buttons, tap targets < 48 px, text that ignores `textScaler`, colour-only meaning.
- **Platform**: Material vs. Cupertino mix, safe areas (`SafeArea`), orientation and tablet layout (`LayoutBuilder`, `MediaQuery`).
- **Responsiveness / performance smells**: heavy work in `build`, non-lazy long lists (`ListView(children:` with many items), images without caching/placeholders.

## 4. Severity
- `high` — user can get stuck, lose data, or cannot complete the feature (missing error state on a network screen, no way back).
- `medium` — confusing or inconsistent, but the goal is reachable.
- `low` — polish, consistency, minor accessibility.

Never claim visual details (exact colours, spacing on device) you didn't read in code or see in a screenshot.
