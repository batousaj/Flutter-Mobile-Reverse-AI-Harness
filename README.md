# Mobile Agent Harness

A harness that runs **specialised AI coding agents** against a Flutter codebase. Each agent has its own skills, role, permissions and output schema. For every run the harness provides:
- an isolated clone of the source;
- the exact Flutter SDK the project pins;
- a readable report;
- a way for agents to question each other.

Claude Code is the default AI agent. Others plug in through a JSON config.

![The desktop app: the whole flow on a sample Flutter app, every step done and guarded](docs/images/pipeline-done.png)

| # | Agent | Skills | What it does |
|---|---|---|---|
| 01 | Flutter Developer | `flutter-dev`, `project-profiling` | Explains and changes code; writes the project profile (`init`) |
| 02 | Unit Test Engineer | `flutter-unit-testing` | Runs unit/widget tests, diagnoses failures, writes tests |
| 03 | Integration Test Engineer | `flutter-integration-testing` | Runs integration tests on a simulator, one file at a time |
| 04 | Business Analyst | `requirement-analysis` | Writes requirements with Given/When/Then, traced to the code (read-only) |
| 05 | Output Guard | `output-validation` | Checks another agent's run: claims, numbers, role (read-only) |
| 06 | Screen & Feature Inventory | `flutter-app-mapping`, `ui-ux-review`, `simulator-build` | Lists every screen and feature, UX notes, simulator build |

- How it works, in detail: **[docs/HARNESS_GUIDE.md](docs/HARNESS_GUIDE.md)**
- Diagrams: **[docs/harness-map.html](docs/harness-map.html)** (open in a browser)

## Requirements

- Python 3.9+ (standard library only) and Git.
- An AI coding agent CLI, logged in. Claude Code (`claude`) is the default; see [Using another AI agent](#using-another-ai-agent). The `mock` provider needs nothing.
- For simulator builds (agents 03 and 06): macOS with Xcode and an iOS simulator. The other agents also run on Windows and Linux.
- No Flutter setup needed: the harness detects the version each project pins and finds or downloads that SDK.

## Quick start

```bash
cd mobile-agent-harness

# 1. Profile the project once: detect its Flutter version, get that SDK, let agent 01 write projects/<name>.json
python3 run.py init --target ../my-app

# 2. Preview an agent's prompt and command without calling the AI
python3 run.py run screen --target ../my-app --dry-run

# 3. Run agents (projects/my-app.json is picked up automatically)
python3 run.py run screen --target ../my-app --keep-workspace
python3 run.py run ba --target ../my-app --task "Write the requirements for the Settings feature"
python3 run.py run guard --input runs/<run-id>

# 4. Read the reports
open out/index.html
```

## Desktop app

```bash
python3 run.py ui            # opens a window (pywebview if installed, else a Chrome/Edge app window)
```

The app is React (Vite + TypeScript); `ui/dist` is the built app, so running it needs only Python. To change the UI, see [ui/README.md](ui/README.md).

The screenshots show a sample shop app run with the `mock` provider, so costs are $0.00.

| While a flow runs | Questions between agents |
|---|---|
| ![The running step glows; steps not run yet are faded](docs/images/pipeline-running.png) | ![Clicking a question link shows what 04 asked 06 and the answers](docs/images/questions.png) |
| **Final report** | **WBS and test results in the final report** |
| ![The final report opened in the app, with downloads](docs/images/final-report.png) | ![WBS with status and remaining effort, then unit test totals](docs/images/final-report-wbs.png) |

- **Pipeline**: the flow as an interactive chart (React Flow), 01 → 06 → 04 → 02 → 03, with the 05 guard result under each step. Orange two-way arcs are the question links (04 ↔ 06, 03 ↔ 04, 03 ↔ 06) with the number of questions asked; they animate while the asking agent runs, and clicking one shows its questions and answers. The step that is running glows; steps that have not run yet are faded. Cards can be dragged; the chart zooms. "Run whole flow" runs every step in order, passes each result to the next step, sets the peers each agent may ask, and guards each step. While the flow runs, the harness keeps the workspaces and the SDK, and cleans them once at the end, also when the flow fails, is stopped, or the app quits.
- **Step panel**: edit the task, input, model, budget and AI agent; run or stop one step; watch its live log; ask a finished run a question.
- **Final report**: when "Run whole flow" ends (also if it fails or is stopped), one report for the whole flow: technology (packages, versions, architecture), features and screens, requirements, WBS, unit test results (passed/failed with root causes), integration test results, and each step's 05 Guard verdict. View it in the app, or download the ZIP (page + CSV files that open in Excel) or a single file.
- **Removing a project** (× on its card) also deletes what the harness made for it: runs, kept workspaces, reports, profile and job logs. The project's own folder is never touched.
- **Runs, Questions, Activity**: every run with its report, every question between agents, and the log of every action.
- **AI agent, SDK & cleanup**: choose and test the provider; see and delete SDKs; set the cleanup defaults.

Every button runs a `run.py` command, so the app behaves exactly like the CLI. The server listens on 127.0.0.1 only and requires a token that changes at each launch. Projects you add are saved under `"ui"` in `harness.local.json`.

## Commands

| Command | What it does |
|---|---|
| `run.py ui` | Open the desktop app: pipeline chart, run/stop steps, live logs, questions, reports, settings |
| `run.py list` / `run.py show <agent>` | List agents / show one agent's model, skills, tools and limits |
| `run.py init --target <app>` | Detect the pinned Flutter version, provide that SDK, write `projects/<app>.json` |
| `run.py run <agent> --target <app>` | Run one agent: `flutter`, `unit`, `integration`, `ba`, `guard`, `screen` (or `01`…`06`) |
| `run.py ask <agent> "<question>"` | Ask a finished run a question (resumes its session) |
| `run.py report --all` | Rebuild the reports in `out/` from `runs/` |
| `run.py setup` | Choose and test the AI agent (Claude Code, Codex, Gemini, …) |
| `run.py clean workspaces\|sdk\|all` | Delete run workspaces and/or the SDKs the harness installed |

Useful `run` options:

| Option | Effect |
|---|---|
| `--task "…"` | The job for this run (default: the agent's `default_task`) |
| `--input file` / `--input runs/<id>` | Put a document, or a previous agent's result, into the prompt |
| `--profile projects/x.json` | Project profile (default: `projects/<target folder>.json` if it exists) |
| `--flutter 3.44.1` | Use this Flutter version (downloaded into the harness cache if missing) |
| `--provider codex` / `--model haiku` / `--budget 1` | AI agent, model and cost limit for this run |
| `--peer screen=runs/<id>` | Which run of another agent this one may ask |
| `--workspace runs/<id>/workspace` | Reuse a prepared clone (skips clone and setup) |
| `--keep-workspace` / `--keep-sdk` | Don't delete the clone / the harness SDK after the run |
| `--dry-run` | Write the prompt and command only |

## Agents asking each other

While they run, agent 04 (BA) may question agent 06, and agent 03 (Integration) may question 06 and 04. The harness resumes the other agent's saved session, so it answers from what it already read. Each exchange is logged in `questions.jsonl`, which the guard reads.

Limits: only allowed peers, at most 5 questions per run, a budget per answer, and an agent that is answering cannot ask further questions.

Run the agent being asked with `--keep-workspace`: its session lives in that workspace.

## Flutter SDK and cleanup

- **Version**: read from `.fvmrc`, `.tool-versions`, CI files (`codemagic.yaml`, GitHub/Bitbucket/GitLab pipelines) or `pubspec.yaml`. Override it with `--flutter`.
- **SDK**: reused if it is already on the machine (harness cache, fvm, or folders listed under `flutter_sdk_dirs` in `harness.local.json`). Otherwise the harness clones it into `~/.mobile-agent-harness/flutter/<version>`, the way `node_modules` is installed on demand.
- **After each run** the harness deletes the run's clone and any SDK it installed. To keep them, use `--keep-workspace` / `--keep-sdk` per run, or set the default in `harness.local.json`: `{"cleanup": {"workspace": false, "sdk": false}}`. SDKs you installed yourself are never deleted.

```bash
python3 run.py clean all --dry-run        # show what would be removed
python3 run.py clean workspaces           # every runs/*/workspace (logs and reports stay)
python3 run.py clean sdk --unused 30      # harness SDKs unused for 30 days
```

## Using another AI agent

```bash
python3 run.py setup                       # agents: installed? verified? what each enforces
python3 run.py setup --provider codex      # make it the default (saved in harness.local.json)
python3 run.py setup --test codex          # send a tiny request to check it works with the harness
python3 run.py run ba --target ../my-app --provider gemini   # or choose per run
python3 run.py run ba --target ../my-app --provider mock     # no AI: try the whole flow for free (CLI only; the app hides mock)
```

| Provider | Status |
|---|---|
| `claude-code` (default), `mock`, `claude-generic` | Verified with this harness |
| `codex`, `gemini`, `qwen`, `copilot`, `cursor`, `opencode`, `aider` | **Unverified** presets, based on each tool's documented non-interactive mode. Run `setup --test` first |

Adding your own agent takes only a config entry in `harness.local.json`. All keys are documented in `harness/providers/cli.py`, and `claude-generic` in `harness/providers/presets.json` is a complete example:

```json
{
  "provider": "my-agent",
  "providers": {
    "my-agent": {
      "binary": "my-agent",
      "command": ["my-agent", "run", "--non-interactive"],
      "prompt": {"via": "arg", "args": ["--prompt", "{prompt}"]},
      "model": {"args": ["--model", "{model}"], "map": {"sonnet": "my-model-large", "haiku": "my-model-small"}},
      "permissions": {"read_only": ["--read-only"], "write": ["--allow-edits"]},
      "output": {"format": "json", "args": ["--json"], "text_path": "result"}
    }
  }
}
```

When an agent can't enforce something itself, the harness covers it:
- skills are inlined into the prompt;
- the JSON answer is extracted and validated, with one retry;
- read-only agents work on a clone and are checked with `git status` afterwards;
- `ask` replays a run's output when the session can't be resumed.

Each report lists what was covered this way under "Guarantees in this run".

## Output

```
runs/<timestamp>-<agent>/   raw log (gitignored): prompt.md, command.sh, meta.json, output.json,
                            stdout.json, questions.jsonl, setup.log, workspace/ (deleted after the run)
out/<project>/<run-id>/     for people: report.html, output.json, screens/*.png (05 Guard runs get none)
out/<project>/flow-<stamp>/ the final flow report: report.html + technology/requirements/wbs/unit-tests/integration-tests .csv
out/index.html              every report
```

## Layout

```
run.py                    entry point
harness/
  cli.py                  the run.py commands (argparse) → harness/commands/
  paths.py, config.py     every folder the harness uses; harness.local.json
  commands/               one module per command: run, init, ask, clean, setup, report, info, ui
  core/                   agents (agent.json loader), schema (JSON checks), prompt (task + profile + input)
  env/                    sdk (Flutter version + SDK), workspace (clone + setup), cleanup
  collab/                 peers: rules and prompt text for agents asking each other
  providers/              AI agent adapters: claude-code (+ claude_cli), mock, generic CLI, presets.json
  reporting/              html_report: out/<project>/<run-id>/report.html; flow_report: the final flow report
  ui/                     desktop app backend: server, actions (POST API), data (GET API), jobs, flow
ui/                       desktop app frontend (React + Vite); built files in ui/dist
agents/<id>/              one agent = agent.json, role.md, task.md, output.schema.json, skills/ (a Claude Code plugin)
projects/*.json           project profiles written by `run.py init`
harness.local.json        this machine only (gitignored): provider, flutter_sdk_dirs, cleanup, ui projects
docs/                     HARNESS_GUIDE.md, harness-map.html
```

Costs in reports are API-price estimates from the AI agent CLI. When Claude Code is logged in through a claude.ai plan, runs count against the plan's usage limits instead of being billed per run.
