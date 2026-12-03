"""Runs one agent as a headless Claude Code session (`claude -p`).

Every harness guarantee is a CLI flag here, so this file is the clearest
place to see what "setting up an agent" actually means.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from harness.core.agents import AgentSpec


@dataclass
class AgentResult:
    ok: bool
    structured: Optional[Dict[str, Any]]
    text: str
    cost_usd: float
    turns: int
    duration_sec: float
    permission_denials: List[Any]
    error: Optional[str]
    raw: Dict[str, Any]


def build_command(
    spec: AgentSpec,
    prompt: str,
    model: Optional[str] = None,
    budget: Optional[float] = None,
    add_dirs: Optional[List[Path]] = None,
    session_id: Optional[str] = None,
    resume: Optional[str] = None,
    allowed_tools: Optional[List[str]] = None,
    schema: Optional[str] = None,
    max_turns: Optional[int] = None,
) -> List[str]:
    cmd = [
        'claude', '-p', prompt,
        # Skills: load only this agent's plugin, and skip user-level settings so
        # skills/plugins installed on this machine don't leak into the agent.
        '--plugin-dir', str(spec.dir),
        '--setting-sources', 'project,local',
        # Role: appended to Claude Code's own system prompt.
        '--append-system-prompt-file', str(spec.role_file),
        # Tools & permissions: anything not allowed is refused, never asked.
        '--allowedTools', ','.join(allowed_tools if allowed_tools is not None else spec.allowed_tools),
        '--permission-mode', 'dontAsk',
        # Output contract: the CLI validates the answer against this schema.
        '--output-format', 'json',
        '--json-schema', schema or spec.schema_file.read_text(),
        # Limits.
        '--model', model or spec.model,
        '--max-turns', str(max_turns or spec.max_turns),
        '--max-budget-usd', str(budget if budget is not None else spec.max_budget_usd),
    ]
    # Memory: every run is saved as a session so other agents can later ask it
    # questions. An answer resumes a *fork* of that session (the agent remembers
    # what it read) and leaves the original untouched for the next question.
    if resume:
        cmd += ['--resume', resume, '--fork-session', '--no-session-persistence']
    elif session_id:
        cmd += ['--session-id', session_id]
    if spec.disallowed_tools:
        cmd += ['--disallowedTools', ','.join(spec.disallowed_tools)]
    if spec.effort:
        cmd += ['--effort', spec.effort]
    for d in add_dirs or []:
        cmd += ['--add-dir', str(d)]
    return cmd


def run(cmd: List[str], cwd: Path, timeout_sec: int, log_dir: Path,
        env: Optional[Dict[str, str]] = None, log_prefix: str = '') -> AgentResult:
    started = time.monotonic()
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_sec,
                              env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        return AgentResult(False, None, '', 0.0, 0, time.monotonic() - started, [], f'timeout after {timeout_sec}s', {})
    duration = time.monotonic() - started
    (log_dir / f'{log_prefix}stdout.json').write_text(proc.stdout)
    (log_dir / f'{log_prefix}stderr.txt').write_text(proc.stderr)

    try:
        raw = json.loads(proc.stdout)
    except json.JSONDecodeError:
        tail = (proc.stderr or proc.stdout)[-800:]
        return AgentResult(False, None, '', 0.0, 0, duration, [], f'claude exited {proc.returncode}, no JSON: {tail}', {})

    structured = raw.get('structured_output')
    is_error = bool(raw.get('is_error')) or raw.get('subtype') != 'success'
    error = None
    if is_error:
        error = f"{raw.get('subtype')} ({raw.get('terminal_reason')})"
    elif structured is None:
        error = 'agent finished without a structured answer'
    return AgentResult(
        ok=error is None,
        structured=structured,
        text=raw.get('result', ''),
        cost_usd=float(raw.get('total_cost_usd') or 0.0),
        turns=int(raw.get('num_turns') or 0),
        duration_sec=duration,
        permission_denials=raw.get('permission_denials') or [],
        error=error,
        raw=raw,
    )
