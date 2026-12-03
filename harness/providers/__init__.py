"""AI agent providers: which coding-agent CLI runs an agent.

The harness (workspace, SDK, profile, prompt, schema, report, cleanup) is the
same for every provider. A provider only turns a Request into a process call
and the process output into an AgentResult.

Kinds:
  claude-code  built in, uses every Claude Code feature (plugins, schema,
               permissions, budget, sessions)
  cli          any other agent CLI, described entirely by a JSON config
               (presets in presets.json, your own in harness.local.json)
  mock         no AI at all: returns a schema-valid sample answer (free)

Selection: --provider, else "provider" in agents/<id>/agent.json, else
"provider" in harness.local.json, else claude-code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

from harness import config
from harness.paths import LOCAL_CONFIG  # noqa: F401  (used by `setup` to save the default)
from harness.providers.base import CAPABILITIES, Provider, Request, execute  # noqa: F401

PRESETS = Path(__file__).with_name('presets.json')
DEFAULT = 'claude-code'


def _local() -> dict:
    return config.load()


def configs() -> Dict[str, dict]:
    """Every known provider: built-in presets, overridden/extended by harness.local.json."""
    merged = json.loads(PRESETS.read_text())
    merged.pop('_doc', None)
    for name, cfg in (_local().get('providers') or {}).items():
        merged[name] = {**merged.get(name, {}), **cfg}
    return merged


def default_name() -> str:
    return _local().get('provider') or DEFAULT


def load(name: Optional[str] = None) -> Provider:
    name = name or default_name()
    cfgs = configs()
    if name not in cfgs:
        raise SystemExit(f'Unknown provider "{name}". Known: {", ".join(sorted(cfgs))}. '
                         'Add your own under "providers" in harness.local.json (see docs).')
    cfg = cfgs[name]
    kind = cfg.get('kind', 'cli')
    if kind == 'claude-code':
        from harness.providers.claude_code import ClaudeCodeProvider
        return ClaudeCodeProvider(name, cfg)
    if kind == 'mock':
        from harness.providers.mock import MockProvider
        return MockProvider(name, cfg)
    from harness.providers.cli import CliProvider
    return CliProvider(name, cfg)
