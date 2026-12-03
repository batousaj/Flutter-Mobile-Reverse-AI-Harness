# Harness Engineering Guide, applied to the Mobile Agent Harness

This document explains **what a harness is**, **how to attach a dedicated skill to each agent**, and how the tool in this directory does that with 6 agents: Flutter, Unit Test, Integration Test, BA, Output Guard and Screen & Feature Inventory.

---

## 1. What a harness is

```
Agent = Model + Harness
```

- The **model** (Claude Sonnet, Opus, Haiku) is the brain: it reads, reasons and writes.
- The **harness** is everything around the model that lets it do real work:
  the tools it may use, its permissions, the context it is given, its skills, the output schema, limits, verification and logging.

The field has gone through three stages:

| Stage | Key question |
|---|---|
| Prompt engineering | How do I phrase the instruction well? |
| Context engineering | *What information* do I give the model? |
| **Harness engineering** | How do I build a *working environment* in which the agent runs for long, correctly, safely and verifiably? |

Claude Code is a ready-made harness from Anthropic. This tool is **a small harness layered on top of Claude Code**: it does not call the API itself, it drives `claude -p` (non-interactive Claude Code) through command-line flags.

---

## 2. Harness components, mapped to this tool

| Component | Purpose | In this tool |
|---|---|---|
| Role | Who the agent is, what it may and may not do | `agents/<id>/role.md` → `--append-system-prompt-file` |
| Skill | Domain knowledge and procedures | `agents/<id>/skills/<skill>/SKILL.md` → `--plugin-dir` |
| Task | The concrete job for this run | `agents/<id>/task.md` + `--task` |
| Project context | Specifics of the target source | `projects/<name>.json` + the source's own `CLAUDE.md` |
| Tools and permissions | Which files it may read/edit, which commands it may run | `allowed_tools` / `disallowed_tools` → `--allowedTools`, `--permission-mode dontAsk` |
| Output schema | The result is JSON with a fixed structure | `output.schema.json` → `--json-schema` |
| Limits | Don't run forever, don't overspend | `max_turns`, `max_budget_usd`, `timeout_sec` |
| Isolation | Don't damage the original source | `workspace: copy` → clone into `runs/<id>/workspace` |
| Observability | Know what the agent did and what it cost | `runs/<id>/` (prompt, command, meta, output, stdout, stderr, questions) |
| Memory and communication | An agent can question another agent's finished run | `--session-id` on every run; `run.py ask` → `--resume <id> --fork-session` |
| Environment | The project's pinned SDK and variables | profile `path` / `env` → PATH and env of setup and agent |
| Verification | Don't trust the agent's word until checked | JSON schema, exit codes, agent 05 Output Guard |

**Golden rule:** anything ordinary code can do with certainty (cloning, running commands, counting, schema checks) **is left to code**. The model only gets the work that needs reasoning: reading and understanding, diagnosing, writing.

---

## 3. Multi-agent: why split into several agents

A single agent that does everything has a long prompt, mixed-up context and needs broad permissions. Splitting by role gives:

1. **Specialisation:** each agent loads only its own skill, so it does better work.
2. **Clean context:** the BA agent isn't distracted by test logs.
3. **Least privilege:** BA and Guard are read-only; only the dev and test agents may edit files.
4. **Parallelism:** independent agents can run at the same time.
5. **Model per job:** easy work uses Haiku or Sonnet, hard work uses Opus.
6. **Cross-checking:** agent 05 does no work itself; it only checks other agents' work.

The cost is more tokens and an extra step to chain or merge results. So only split when the pieces of work are genuinely different.

---

## 4. What a skill is

A skill is **a directory containing a `SKILL.md` file**:

```markdown
---
name: flutter-unit-testing
description: Use when running, diagnosing or writing Flutter unit and widget tests ...
---

# Flutter unit & widget testing
... procedures, commands, conventions, checklists ...
```

On-demand loading (progressive disclosure):

1. At startup the agent **sees only each skill's `name` and `description`**, which is very cheap.
2. When the current work matches a `description`, the agent calls the `Skill` tool and **only then loads the full content**.
3. A skill can ship extra files (`references/*.md`, scripts) for the agent to read when needed.

Therefore:
- **The `description` decides whether a skill gets used.** Write it as "Use when …", naming the situations and keywords clearly.
- Skill content should be **immediately actionable procedure**: concrete commands, verification steps, classification criteria. Avoid generic theory.

### Role vs. skill vs. task

| | Role (`role.md`) | Skill (`SKILL.md`) | Task (`task.md` + `--task`) |
|---|---|---|---|
| Answers the question | Who am I, what are my limits? | How do I do X correctly? | What needs doing this time? |
| Changes when | Rarely | The procedure is improved | Every run |
| Reusable by | That agent only | **Several agents** or projects | No one |
| Example | "You do not change code in `lib/`" | "Run `flutter test --reporter failures-only`…" | "Diagnose the failing login tests" |

---

## 5. How the tool attaches a dedicated skill to each agent

**Every agent directory is also a Claude Code plugin:**

```
agents/02-unit-test/
├── .claude-plugin/plugin.json      ← plugin declaration: {"name": "agent-unit-test", ...}
├── skills/
│   └── flutter-unit-testing/
│       └── SKILL.md                ← this agent's own skill
├── agent.json                      ← harness configuration: model, permissions, limits
├── role.md                         ← role
├── task.md                         ← prompt template ({{task}}, {{input}}, {{profile}}, {{skills}})
└── output.schema.json              ← output schema
```

At run time the harness builds this command (see `harness/providers/claude_cli.py`):

```bash
claude -p "<prompt rendered from task.md>" \
  --plugin-dir agents/02-unit-test \              # (1) load EXACTLY this agent's skill
  --setting-sources project,local \               # (2) ignore user-level plugins/skills installed on the machine
  --append-system-prompt-file agents/02-unit-test/role.md \
  --allowedTools "Skill,Read,Grep,Glob,Edit,Write,Bash(flutter test *),..." \
  --disallowedTools "Bash(git commit *),Bash(git push *)" \
  --permission-mode dontAsk \                     # disallowed tools are denied, not prompted for
  --output-format json --json-schema "$(cat output.schema.json)" \
  --model sonnet --max-turns 40 --max-budget-usd 2 \
  --session-id <uuid>                             # saved, so other agents can ask it questions later
```

- **(1)** `--plugin-dir` loads this plugin **for that session only**. The skill's namespaced name is `agent-unit-test:flutter-unit-testing`.
- **(2)** `--setting-sources project,local` keeps plugins you installed for yourself (Postman, …) **out of** the agent. The agent still reads the target source's `CLAUDE.md` and `.claude/`, because that is project context it needs.
- `task.md` states "Your skills: agent-unit-test:flutter-unit-testing" and `role.md` requires "invoke your skill first". That way the agent is sure to use the skill rather than merely being able to.
- The `Skill` tool must be in `allowed_tools`, otherwise the agent cannot invoke skills.

> Verified on this machine (Claude Code 2.1.333): an agent loaded with `--plugin-dir` + `--setting-sources project,local` sees the plugin's skill, quotes the skill content correctly, and does not see the user-level Postman skills.

**Sharing one skill across agents:** copy (or symlink) the skill directory into the other agent's `skills/`. Or split it out into a separate "skill pack" plugin and add a second `--plugin-dir` in `claude_cli.py`.

---

## 6. The six agents in the tool

| # | Agent | Skill | Permissions | Workspace | Main output |
|---|---|---|---|---|---|
| 01 | Flutter Developer | `flutter-dev` | read, edit, `dart analyze/format`, `build_runner` | clone | findings, files_changed, checks (exit codes) |
| 02 | Unit Test Engineer | `flutter-unit-testing` | read, edit tests, `flutter test` | clone | totals, failures (category + cause), tests_written |
| 03 | Integration Test Engineer | `flutter-integration-testing` | read, edit tests, `flutter test integration_test`, `simctl` (no erase) | clone | device, per-file results, excluded |
| 04 | Business Analyst | `requirement-analysis` | **read-only** | original source | requirements + Given/When/Then + implementation status + evidence, ambiguities |
| 05 | Output Guard | `output-validation` | **read-only** + re-run test/analyze | workspace of the run under review | verdict, score, checks, unsupported_claims, recommended_action |
| 06 | Screen & Feature Inventory | `flutter-app-mapping`, `ui-ux-review`, `simulator-build` | **read-only** source + `flutter build` for simulator, `simctl`/`adb` install, launch, screenshot (no erase/uninstall) | clone | app (entry points, router, flavors), screens, features, ux_findings, build (exit code, launch screenshot) |

Agents 02 and 03 **do not change application code**: they only describe the cause for agent 01 to fix. This boundary lives in `role.md` and gives each agent a clear responsibility.

Agent 06 is the only agent with **several skills**: `flutter-app-mapping` finds every route and screen, `ui-ux-review` describes each screen's layout, UI states and UX issues, and `simulator-build` builds, installs and launches the app and captures the launch screen. It runs on a clone because the build writes to `build/`; `Edit` and `Write` are denied so the source stays untouched. It cannot tap through the app, so only the first screen gets a screenshot. Its inventory is a good `--input` for agent 04 (BA) or for planning agent 03's integration tests.

---

## 7. Output assurance: four layers of checks

Agent 05 is only one of four layers:

| Layer | Who checks | What is checked | Where |
|---|---|---|---|
| 1. Structure | Claude Code CLI | Output matches the JSON schema (all fields, correct types, valid enums) | `--json-schema` → `structured_output` |
| 2. Execution | Harness (Python code) | Finished or errored, ran out of turns or budget, any tools denied | `claude_cli.run()` → `meta.json` (`ok`, `error`, `permission_denials`) |
| 3. Content | Agent 05 Output Guard | Does it fully answer the task? Are the `path:line` citations correct? Do the numbers match a re-run? Did it touch files outside its scope? | `agents/05-output-guard/skills/output-validation` |
| 4. Decision | A human | Whether to accept or apply the changes | read `output.json` and `recommended_action` |

Example from a trial run on a real Flutter app:

- Agent 04 (BA), scoped to one feature: 3 requirements with `path:line` evidence, 6 ambiguity questions. 7 turns, about $0.21, 31 seconds.
- Agent 05 reviewed that result: verdict `pass`, score 93. Every `path:line` citation matched the code. Agent 05 found **one unsupported point**: the BA assigned must/should priorities that the code doesn't state; they should have been `unknown`. 7 turns, about $0.23, 23 seconds.

This shows layer 3 is worth having: layer 1 couldn't catch that mistake because the JSON was perfectly valid.

---

## 8. Agents asking each other

Each agent is a separate `claude -p` process that exits when it is done, so agents cannot chat live. The harness gives them **memory** and a **question command** instead:

1. **Every run is saved as a session.** The harness passes `--session-id <uuid>` and stores the id in `meta.json`.
2. **`run.py ask <agent> "<question>"` resumes that session.** It runs `claude -p "<question>" --resume <session_id> --fork-session` inside the workspace that run used. The answering agent still remembers the code it read, so it answers fast and cheap. `--fork-session` answers on a copy, so the original session stays clean for the next question.
3. **An agent can run `ask` itself, mid-run.** If `agent.json` has an `ask` block, the harness adds a section to the prompt listing the peers and the exact command, allows `Bash(python3 <root>/run.py ask *)`, and tells `ask` (through environment variables) which run is asking.

```
04 BA (running) ──Bash──► run.py ask screen "…?" ──► claude --resume <06 session> --fork-session
      ▲                                                       │ (read-only: Skill, Read, Grep, Glob)
      └──────────────── JSON {answer, evidence, confidence, not_known} ◄──┘
```

`agent.json`:
```json
"ask": {"can_ask": ["06-screen-inventory"], "max_questions": 5, "answer_budget_usd": 0.5}
```

Guard rails, enforced in code (`harness/collab/peers.py` and `harness/commands/ask.py`):

| Rule | Why |
|---|---|
| Only peers in `can_ask` | Each agent asks the owner of the information, nobody else |
| At most `max_questions` per run | No endless questioning |
| `answer_budget_usd`, 15 turns, 600 s per answer | An answer can't cost more than a small run |
| The answering agent is read-only and **cannot ask** further | No A→B→A loops |
| Every Q&A logged in `questions.jsonl` (asker) and `answers.jsonl` (peer) | The output guard reads them and checks the agent used the answers correctly |

Which run gets asked: `--peer screen=runs/<id>` on `run`, otherwise the latest successful run of that agent. You can also ask from the terminal: `python3 run.py ask screen "Which screens need sign-in?"`.

Today agent 04 (BA) may ask 06, and agent 03 (Integration) may ask 06 and 04. Their output has a `questions_asked` list (question, answer summary, how it was used).

---

## 8b. Project profiles and the Flutter SDK

A profile (`projects/<name>.json`) holds what is true for one project only: the Flutter version it pins, environment variables, setup, checks, build and integration commands, and rules from its own docs. Agents stay generic; adding a project means adding a profile.

You don't write it by hand:

```bash
python3 run.py init --target ../my-app            # writes projects/my-app.json (or my-app.new.json if one exists)
```

1. **Code detects the Flutter version** (`harness/env/sdk.py`), in this order: `.fvmrc`, `.fvm/fvm_config.json`, `.tool-versions`, CI files (`codemagic.yaml`, `bitbucket-pipelines.yml`, `.github/workflows/*`, `.gitlab-ci.yml`), `pubspec.yaml` `environment.flutter`, and finally the newest stable Flutter whose Dart satisfies `environment.sdk`.
2. **Code provides that SDK**: one already on the machine (harness cache `~/.mobile-agent-harness/flutter/<version>`, fvm caches, folders in `harness.local.json` → `flutter_sdk_dirs`), otherwise a shallow `git clone` of that Flutter tag into the harness cache.
3. **Agent 01 writes the rest** with its `project-profiling` skill, read-only and in place: setup (codegen, l10n), checks as CI runs them, flavors and dart-define files, integration tests that can't run on a simulator, and the project's rules, each with `path:line` evidence. Unknowns become open questions instead of guesses.
4. **Code fills the device** (a booted or the newest available iPhone simulator) and writes the profile with `"flutter_version"` instead of a machine path.

At run time the harness puts that SDK first on PATH for setup and for the agent, and tells the agent so in the prompt.

**Choosing the version yourself:** `run.py run <agent> --flutter 3.44.1` (or `init --flutter`) overrides the detected version; if that SDK isn't on the machine, the harness clones it into its cache first.

**Cleanup after each run** (defaults, like a throwaway `node_modules`):

| What | Default | Keep it |
|---|---|---|
| `runs/<id>/workspace` (the clone, ~0.7 GB after an iOS build) | deleted after the report is written | `--keep-workspace`, or `"cleanup": {"workspace": false}` in `harness.local.json` |
| Flutter SDK in `~/.mobile-agent-harness/flutter/<version>` (~4 GB) | deleted, unless another run is using it (lock per process) | `--keep-sdk`, or `"cleanup": {"sdk": false}` |
| SDKs you installed (fvm, `flutter_sdk_dirs`) | never deleted | – |

Keep the workspace when a later step needs it: agent 02/03 testing code that 01 just changed (`--workspace`), `run.py ask` (it resumes the session inside that workspace), or the guard re-running commands in it. Deleting the SDK after every run means each run downloads it again (several minutes); turn SDK cleanup off on a machine that runs agents often.

Manual cleanup:
```bash
python3 run.py clean workspaces            # every runs/*/workspace (logs and reports stay)
python3 run.py clean sdk                   # list cached SDKs, size, last use
python3 run.py clean sdk --unused 30       # remove SDKs unused for 30 days
python3 run.py clean sdk --version 3.44.1  # remove one version
python3 run.py clean all --dry-run         # show what would go
```

Why not a Docker container: on macOS a container is Linux, so it can't run Xcode or the iOS simulator. A per-version SDK cache gives the same isolation for Flutter and still builds for iOS.

---

## 8c. Any AI agent (providers)

The harness drives Claude Code by default, but nothing outside `harness/providers/` depends on it. A **provider** turns a request (prompt, role, skills, schema, allowed tools, limits, session) into one CLI call and turns the output back into a result.

| Provider kind | How it is defined | Notes |
|---|---|---|
| `claude-code` | built in (Python) | every guarantee is a native flag |
| `cli` | **only JSON**: `presets.json` or your `harness.local.json` | Codex, Gemini, Qwen, Copilot, Cursor, OpenCode, Aider presets ship with the tool |
| `mock` | built in | no AI, schema-valid answers from `agents/<id>/mock.json` or the schema; free, for demos and CI |

Each provider declares five capabilities. When one is missing, the harness covers it:

| Capability | Native (e.g. Claude Code) | Covered by the harness |
|---|---|---|
| skills | plugin per agent (`--plugin-dir`) | `SKILL.md` text inlined into the prompt |
| schema | CLI validates `--json-schema` | harness extracts the JSON (whole text, fenced block or last `{...}`), validates it, asks once for a fix |
| permissions | allow-list / sandbox flags | read-only agents forced onto a clone; after the run `git status` flags any change (`unexpected_changes`) |
| budget | cost limit flag | only the timeout limits the run |
| sessions | `--session-id` / `--resume` | `ask` gives a fresh session the run's task and answer as memory |

Selection order: `--provider`, then `"provider"` in `agents/<id>/agent.json` (e.g. run the guard on a different AI than the agent it checks), then `"provider"` in `harness.local.json`, then `claude-code`. `ask` answers with the provider and model that produced the run.

Verified with this harness: `claude-code`, `mock`, `claude-generic` (Claude Code driven purely through the generic JSON config, used as the reference config). The other presets follow each tool's documented non-interactive mode but are **unverified**: flags change between versions, so run `python3 run.py setup --test <name>` and adjust the config before relying on one.

---


```bash
cd mobile-agent-harness

python3 run.py list                 # list agents
python3 run.py show unit            # show one agent's configuration

# Show the prompt and command that would run, WITHOUT calling Claude (free)
python3 run.py run unit --target ../my-app --dry-run

# Real runs
python3 run.py init     --target ../my-app          # once: writes projects/my-app.json, used automatically
python3 run.py run ba    --target ../my-app --input path/to/requirement.md
python3 run.py run unit  --target ../my-app --task "Run the tests in test/features/auth and diagnose the failures"
python3 run.py run screen --target ../my-app --keep-workspace
python3 run.py run guard --input runs/<run-id-of-previous-agent>

# Ask a finished run a question (resumes its session)
python3 run.py ask screen "Which screens require sign-in?"
```

Useful options:

| Option | Effect |
|---|---|
| `--task "…"` | Give a specific job (defaults to `default_task` in `agent.json`) |
| `--input file` | Put a requirement document or log into the prompt |
| `--input runs/<id>` | Feed in a previous agent's result (used by agent 05) |
| `--profile projects/x.json` | Project specifics from `run.py init`: `flutter_version`, `env`, setup and build commands, flavor, tests to exclude |
| `--peer screen=runs/<id>` | Which run of a peer this agent may ask (default: latest successful run) |
| `--workspace runs/<id>/workspace` | Reuse an already set-up workspace, skipping clone and `pub get` |
| `--skip-setup` | Don't run the setup commands |
| `--model opus` / `--budget 3` | Change the model or budget for this run |
| `--copy` / `--in-place` | Force running on a clone or directly on the source |

Each run creates `runs/<timestamp>-<agent>/`:

```
prompt.md      rendered prompt
command.sh     full claude command (can be re-run by hand)
meta.json      agent, model, skills, schema, ok/error, cost, turns, duration, denied tools
output.json    structured result
stdout.json    raw result from Claude Code
stderr.txt     errors
setup.log      clone and setup log (if any)
questions.jsonl questions this agent asked other agents, with the answers
answers.jsonl  questions other agents asked this run (ask-NN-stdout.json holds each raw answer)
workspace/     the clone the agent worked in (if workspace = copy)
```

When the run finishes the harness also writes a readable report to `out/<project>/<run-id>/` (`report.html`, `output.json`, and any screenshots from `workspace/build/harness/screens/`) and refreshes `out/index.html`. The report is generated from the output JSON, so new agents get one without extra code. Rebuild them with `python3 run.py report --all`.

---

## 10. Adding a new agent or skill

1. Copy the most similar agent directory, e.g. `cp -r agents/04-ba-analyst agents/07-security`.
2. Change `name` in `.claude-plugin/plugin.json` (must be unique, e.g. `agent-security`).
3. Edit `agent.json`: `id`, `name`, `model`, `skills`, `allowed_tools` (remember to keep `Skill`), limits and `workspace`.
4. Write `role.md` (role and boundaries) and `output.schema.json` (what you want back).
5. Rename the skill directory and write `SKILL.md`, taking care over the `description`.
6. Run `python3 run.py run 07 --target … --dry-run` to inspect the prompt, then do a real run with a low `--budget`.
7. Have agent 05 review the first few runs to tune the skill.

Tip for writing good skills: every time agent 05 catches a mistake (such as "priority assigned without evidence"), **add a one-line rule to the skill** of the agent that made it. This is the main improvement loop of harness engineering.

---

## 11. Combining agents later

Each agent currently runs on its own. To chain them into a pipeline, all you need is a script that calls `harness.cli.main([...])` or runs `run.py` in order, passing the previous step's `runs/<id>` as `--input` to the next:

```
04 BA  ──► 05 guard ──► 01 Flutter (implements the requirement) ──► 05 guard
                                     │
                     ┌───────────────┴───────────────┐
                     ▼                               ▼
              02 Unit Test                  03 Integration Test      (parallel)
                     └───────────────┬───────────────┘
                                     ▼
                                 05 guard ──► fail? back to 01 (at most 2 times)
```

Tips for chaining:
- Agents 01, 02 and 03 should **share one workspace** (`--workspace`) so the tests run against the code that was just changed.
- Run in parallel with `concurrent.futures.ThreadPoolExecutor`. Each agent is its own `claude` process.
- Set a **total budget** and a **maximum number of fix rounds** in the orchestration script.
- The pipeline's pass/fail decision should rest on **real exit codes** (re-running `flutter test` from code) together with agent 05's verdict, not on what an agent reports about itself.

---

## 12. Current limitations and next steps

- `stdout.json` holds only the **final result**, not each step the agent took. To see the full process (which skills it invoked, which files it read), switch to `--output-format stream-json --verbose` and save each line. That is the basis for a "Live progress" screen like Auto Agent.
- The cloned workspace contains only **committed code**, not work in progress.
- Agents 01, 02, 03 and 06 have only been checked with dry runs. For the first real run, use a low `--budget` and a narrow `--task`, e.g. a single test directory.
- Agents 03 and 06 need a simulator. The first iOS build takes several minutes, so their `timeout_sec` is set to 3600.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Harness | Everything around the model: tools, permissions, context, skills, limits, verification |
| Headless | Claude Code running non-interactively (`claude -p`), driven by a script |
| Skill | A directory with a `SKILL.md`: knowledge and procedures loaded when needed |
| Plugin | A package containing skills (and possibly commands, hooks, MCP servers) loaded into Claude Code |
| Structured output | JSON output checked by the CLI against a schema (`structured_output`) |
| Gate | A mandatory checkpoint, e.g. exit code 0 or verdict `pass` |
| Workspace | The directory the agent works in: a clone or the source itself |
| Session | A saved Claude Code conversation; `--resume` continues it, `--fork-session` continues a copy |
| Progressive disclosure | Load only skill descriptions up front, load the content when needed |
