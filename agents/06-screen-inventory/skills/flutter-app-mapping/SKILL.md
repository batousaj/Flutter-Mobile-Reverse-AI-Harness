---
name: flutter-app-mapping
description: Use when listing or mapping all screens, routes, navigation flows and user-facing features of a Flutter app (go_router, auto_route, Navigator/MaterialPageRoute, GetX routes, bottom tabs, dialogs, bottom sheets).
---

# Flutter app mapping

Goal: a complete inventory of screens and features, every item backed by `path:line`.

## 1. Learn the project shape
1. `CLAUDE.md`, `README.md`, `pubspec.yaml` — router package, state management, flavors, l10n.
2. `lib/main*.dart` — entry points (one per flavor?), the root `MaterialApp`/`CupertinoApp`, `home:`/`initialRoute`/`routerConfig`.
3. Tech stack for `tech_stack`: Flutter/Dart versions (`pubspec.yaml` environment, `.fvmrc`/`.fvm`), platforms (`android/`, `ios/`, `web/`… folders), architecture (clean/MVVM/BLoC layers as the folders show it), every direct dependency in `pubspec.yaml` with its resolved version from `pubspec.lock` and what the app uses it for, and backend services (Firebase products, REST/GraphQL base URLs by name, payment/maps SDKs).
4. Folder layout: feature-first (`lib/features/<x>/presentation`) or layer-first (`lib/screens`, `lib/pages`, `lib/views`). Feature folder names are your first feature list.

## 2. Find every screen (use all sources, then de-duplicate)
- **Router config**: `GoRoute(`, `ShellRoute(`, `StatefulShellRoute`, `@RoutePage`/`AutoRoute(`, `routes: {`, `onGenerateRoute`, `GetPage(`. Record path, name, widget, guards/redirects, parent shell.
- **Imperative navigation**: `Navigator.push`, `MaterialPageRoute(`, `CupertinoPageRoute(`, `context.go(`, `context.push(`, `Get.to(`, `router.push(` — screens reached without a named route.
- **Screen-level widgets**: classes ending in `Screen`, `Page`, `View` that return a `Scaffold`/`CupertinoPageScaffold`.
- **Tabs and shells**: `BottomNavigationBar`, `NavigationBar`, `TabBar`, `IndexedStack`, `CupertinoTabScaffold` — each tab is a screen.
- **Overlays that act as screens**: `showDialog`, `showModalBottomSheet`, `showCupertinoModalPopup` with substantial content (forms, pickers). List them as `dialog`/`bottom_sheet`.
- Mark screens that exist in code but are never navigated to as `orphan` (search for their class name outside their own file).

## 3. For each screen record
- name, kind (`page`, `tab`, `dialog`, `bottom_sheet`), route (or `null`), widget class with `path:line`;
- how the user gets there (`entry_points`: from which screens/actions) and where it leads (`navigates_to`);
- state/data source (provider, bloc, controller, repository it reads);
- guards: auth required, role/permission, feature flag, platform-only.

## 4. Group into features
A feature = a user goal (sign in, browse a catalogue, check out, settings…). Use feature folders, domain words in strings files and routes. For each feature: screens involved, key user actions, external dependencies (API, BLE, camera, push, storage, offline cache), and `path:line` evidence. Flag features that are partially wired (screen exists, route missing, TODO, disabled flag).

## 5. Completeness check before answering
- Every route in the router config appears in `screens`.
- Every `*Screen/*Page` class appears or is explained (orphan, abstract base, test-only).
- `summary` states the counts: routes, screens, dialogs/sheets, features, orphans.
