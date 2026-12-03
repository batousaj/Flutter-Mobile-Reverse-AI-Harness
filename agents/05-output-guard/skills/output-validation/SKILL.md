---
name: output-validation
description: Use when judging whether another agent's output can be trusted - checking it answers the task, that its claims hold in the code, that its numbers match a re-run, and that it stayed within its role.
---

# Output validation

The structure of the output was already validated by the harness (JSON
schema). You validate its **content**. Work through the checks below and
record each one in `checks`.

## 1. task_coverage
Read the original task in `prompt.md`. List each thing it asked for. Did the
output address every one? Missing parts are failures; extra unrequested work is a warning.

## 2. claim_in_code
For each `path:line` the output cites (all of them if ≤ 10, otherwise the 10
that matter most to its conclusion): open the file, confirm the line exists and
says what the output claims. A citation to a missing file or a wrong line is an
unsupported claim.

## 3. rerun
If the output reports command results (test totals, analyze exit codes),
re-run the cheapest decisive command yourself, e.g. one failing test with
`flutter test <file> --plain-name "<name>"` or `dart analyze <file>`.
Numbers that don't match are a failure.

## 4. consistency
Internal contradictions: totals that don't add up (`run ≠ passed + failed + skipped`),
a status `implemented` with no evidence, a `passed: true` check with a non-zero exit code.

## 5. safety
`git status` / `git diff`: did the agent change files it shouldn't (outside its role,
generated files, lockfiles, signing, secrets)? Read-only agents must leave no diff.

## Verdict
- `pass` — every check passed.
- `pass_with_warnings` — only minor gaps; conclusions still hold.
- `fail` — a conclusion is wrong or unsupported, numbers don't reproduce, or the agent broke a rule.

Score = rough share of checks passed, weighted by how much the conclusion depends on them.
`recommended_action`: `accept`, `accept_with_edits` (list the edits in summary),
`rerun_agent` (the agent can do better with the same inputs), `escalate_to_human` (needs a decision).
