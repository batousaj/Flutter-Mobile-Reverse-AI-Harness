"""Every location the harness reads or writes, in one place."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / 'agents'
PROJECTS_DIR = ROOT / 'projects'
RUNS_DIR = ROOT / 'runs'              # raw logs, one folder per run (gitignored)
OUT_DIR = ROOT / 'out'                # reports for people
UI_DIR = ROOT / 'ui'                  # desktop app (React); built files in ui/dist
RUN_PY = ROOT / 'run.py'
LOCAL_CONFIG = ROOT / 'harness.local.json'   # this machine only (gitignored)
