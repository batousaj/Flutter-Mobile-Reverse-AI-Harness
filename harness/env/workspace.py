"""Decides where an agent works.

Agents that edit files or run builds work on a disposable clone under
runs/<id>/workspace, so the source you hand in is never modified. Read-only
agents may work in place.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional


def sdk_paths(profile: dict) -> List[str]:
    """PATH entries for the project: the pinned Flutter SDK (found or installed) and any extra paths."""
    from harness.env import sdk  # local import: sdk may download, keep it off the import path of dry tools
    paths = []
    if profile.get('flutter_version'):
        paths.append(sdk.bin_dir(profile['flutter_version']))
    return paths + [os.path.expanduser(p) for p in (profile.get('path') or [])]


def profile_env(profile: dict) -> Dict[str, str]:
    """Environment a project needs: extra PATH entries (a pinned SDK) and variables."""
    env = {k: str(v) for k, v in (profile.get('env') or {}).items()}
    extra = sdk_paths(profile)
    if extra:
        env['PATH'] = os.pathsep.join(extra + [os.environ.get('PATH', '')])
    return env


def _sh(cmd: str, cwd: Path, log: Path, env: Optional[Dict[str, str]] = None) -> None:
    with log.open('a') as fh:
        fh.write(f'\n$ {cmd}\n')
        fh.flush()
        proc = subprocess.run(cmd, cwd=cwd, shell=True, stdout=fh, stderr=subprocess.STDOUT,
                              env={**os.environ, **(env or {})})
    if proc.returncode != 0:
        raise SystemExit(f'Setup step failed ({proc.returncode}): {cmd}\nSee {log}')


def prepare(target: Path, run_dir: Path, mode: str, ref: str, setup: List[str], skip_setup: bool,
            env: Optional[Dict[str, str]] = None) -> Path:
    if mode == 'in-place':
        return target

    workspace = run_dir / 'workspace'
    log = run_dir / 'setup.log'
    if (target / '.git').exists():
        # A clone carries committed code only: local edits, signing tweaks and
        # a lockfile rewritten by another SDK stay out of the agent's copy.
        _sh(f'git clone --quiet --local "{target}" "{workspace}"', run_dir, log)
        _sh(f'git checkout --quiet {ref}', workspace, log)
    else:
        shutil.copytree(target, workspace, ignore=shutil.ignore_patterns('build', '.dart_tool', 'Pods'))

    if not skip_setup:
        for cmd in setup:
            print(f'  setup: {cmd}')
            _sh(cmd, workspace, log, env)
    return workspace
