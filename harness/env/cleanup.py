"""What the harness removes after a run: the workspace clone and SDKs it installed."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from harness import config
from harness.env import sdk


def changed_files(cwd: Path, target: Path) -> Optional[List[str]]:
    """Files changed in a cloned workspace (git status), or None when it can't be checked."""
    if cwd is None or cwd == target or not (cwd / '.git').exists():
        return None
    out = subprocess.run(['git', 'status', '--porcelain'], cwd=cwd, capture_output=True, text=True).stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def cleanup_policy() -> dict:
    """Defaults: delete the run's workspace and the harness-installed SDK after each run.

    Override per machine in harness.local.json: {"cleanup": {"workspace": false, "sdk": false}},
    or per run with --keep-workspace / --keep-sdk.
    """
    policy = {'workspace': True, 'sdk': True}
    policy.update(config.load().get('cleanup', {}))
    return policy


def cleanup_after_run(agent_id: str, run_dir: Path, cwd: Optional[Path], own_workspace: bool,
                      version: Optional[str], keep_workspace: bool, keep_sdk: bool) -> None:
    policy = cleanup_policy()
    ws = run_dir / 'workspace'
    if own_workspace and ws.is_dir():
        if policy['workspace'] and not keep_workspace:
            shutil.rmtree(ws, ignore_errors=True)
            meta_file = run_dir / 'meta.json'
            if meta_file.exists():
                meta = json.loads(meta_file.read_text())
                meta['workspace_removed'] = True
                meta_file.write_text(json.dumps(meta, indent=2, ensure_ascii=False))
            print(f'[{agent_id}] workspace removed (use --keep-workspace to keep it for a follow-up agent, ask or guard)')
        else:
            print(f'[{agent_id}] workspace kept: {ws}')
    if version and policy['sdk'] and not keep_sdk:
        found = sdk.find(version)
        if found and sdk.in_cache(found):
            sdk.remove(version, log=lambda m: print(f'[{agent_id}]{m}'))
        elif found:
            print(f'[{agent_id}] Flutter {version} kept: {found} was not installed by the harness')

