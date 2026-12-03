"""`run.py setup`: choose the AI agent the harness drives, and check it works.

    python3 run.py setup                     list providers, what each enforces, which are installed
    python3 run.py setup --provider codex    make it the default (written to harness.local.json)
    python3 run.py setup --test codex        run a tiny request through it and check the JSON contract
"""

from __future__ import annotations

import json
import sys
import tempfile
import uuid
from pathlib import Path

from harness import providers
from harness.core.agents import AgentSpec
from harness.providers.base import CAPABILITIES

SMOKE_SCHEMA = {
    'type': 'object',
    'properties': {'status': {'enum': ['ready']}, 'agent': {'type': 'string'}, 'sum': {'type': 'integer'}},
    'required': ['status', 'agent', 'sum'],
}
SMOKE_PROMPT = ('Without using any tool, reply with a JSON object: "status" is "ready", "agent" is the name of the '
                'AI coding agent you are, and "sum" is 17 + 25.')


def _save_default(name: str) -> None:
    path = providers.LOCAL_CONFIG
    cfg = json.loads(path.read_text()) if path.is_file() else {}
    cfg['provider'] = name
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + '\n')


def _table() -> None:
    default = providers.default_name()
    keys = list(CAPABILITIES)
    print(f'{"":2}{"provider":16}{"installed":11}{"verified":10}' + ''.join(f'{k:13}' for k in keys))
    for name in sorted(providers.configs(), key=lambda n: (n not in ('claude-code', 'mock'), n)):
        p = providers.load(name)
        caps = p.capabilities()
        mark = '*' if name == default else ' '
        print(f'{mark} {name:16}{("yes" if p.available() else "no"):11}{("yes" if p.verified else "no"):10}'
              + ''.join(f'{("native" if caps[k] else "harness"):13}' for k in keys))
    print('\n* = default.  native: the agent enforces it.  harness: the harness covers it instead:')
    for k, v in CAPABILITIES.items():
        print(f'  {k:12} {v}')
    print('\nAdd your own agent under "providers" in harness.local.json (keys: harness/providers/cli.py).')


def smoke_test(name: str) -> int:
    p = providers.load(name)
    if not p.available():
        print(f'[setup] {name}: not installed (looked for "{p.cfg.get("binary") or p.cfg.get("command", ["?"])[0]}")')
        return 1
    smoke_dir = Path(__file__).resolve().parent.parent / 'providers' / 'smoke'
    spec = AgentSpec(id='smoke', name='Smoke test', description='', model='haiku', max_turns=3, max_budget_usd=0.2,
                     timeout_sec=300, workspace='in-place', allowed_tools=[], disallowed_tools=[], skills=[],
                     default_task='', dir=smoke_dir)
    with tempfile.TemporaryDirectory() as tmp:
        req = providers.Request(spec=spec, prompt=SMOKE_PROMPT, cwd=Path(tmp), run_dir=Path(tmp),
                                schema=json.dumps(SMOKE_SCHEMA), allowed_tools=[], disallowed_tools=[],
                                model='haiku', budget=0.2, max_turns=3, timeout=300, session_id=str(uuid.uuid4()))
        print(f'[setup] testing {name}: {" ".join(a if len(a) < 60 else "<prompt>" for a in p.command(req))}')
        result = providers.execute(p, req)
    if result.ok and result.structured and (result.structured.get('sum') == 42 or p.kind == 'mock'):
        print(f'[setup] {name}: OK  answer={json.dumps(result.structured)}  '
              f'{result.duration_sec:.0f}s  ${result.cost_usd:.3f}')
        return 0
    print(f'[setup] {name}: FAILED  {result.error or "wrong answer"}\n  raw text: {(result.text or "")[:400]}')
    return 1


def cmd_setup(args) -> int:
    if args.test:
        return smoke_test(args.test)
    if args.provider:
        providers.load(args.provider)   # fails loudly on an unknown name
        _save_default(args.provider)
        print(f'[setup] default provider: {args.provider}  (saved in {providers.LOCAL_CONFIG.name})')
        return 0
    _table()
    if sys.stdin.isatty() and not args.list:
        choice = input(f'\nDefault provider [{providers.default_name()}]: ').strip()
        if choice:
            providers.load(choice)
            _save_default(choice)
            print(f'[setup] default provider: {choice}. Check it with: python3 run.py setup --test {choice}')
    return 0
