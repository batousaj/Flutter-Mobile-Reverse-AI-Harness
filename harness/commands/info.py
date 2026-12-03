"""`run.py list` and `run.py show <agent>`."""

from __future__ import annotations

import argparse
import json

from harness.core.agents import list_agents, load_agent


def cmd_list(_: argparse.Namespace) -> int:
    for a in list_agents():
        print(f'{a.id:<22} {a.name:<26} model={a.model:<7} skills={",".join(a.skills)}')
        print(f'{"":<22} {a.description}')
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    a = load_agent(args.agent)
    print(json.dumps({
        'id': a.id, 'name': a.name, 'model': a.model, 'workspace': a.workspace,
        'skills': a.qualified_skills(), 'allowed_tools': a.allowed_tools,
        'disallowed_tools': a.disallowed_tools, 'max_turns': a.max_turns,
        'max_budget_usd': a.max_budget_usd, 'timeout_sec': a.timeout_sec,
    }, indent=2, ensure_ascii=False))
    return 0

