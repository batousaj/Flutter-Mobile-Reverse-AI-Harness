"""No AI: returns a schema-valid answer, so the whole harness can be tried for free.

Answer = agents/<id>/mock.json if it exists (a realistic fixture you write),
otherwise a minimal value generated from the agent's output schema.
Useful for CI, for demos, and as the simplest example of a provider.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Dict, List

from harness.core import schema as schema_mod
from harness.providers.claude_cli import AgentResult
from harness.providers.base import Provider, Request


class MockProvider(Provider):
    kind = 'mock'

    def capabilities(self) -> Dict[str, bool]:
        # Nothing runs, so nothing can break a rule; sessions are simulated.
        return {'skills': True, 'schema': True, 'permissions': True, 'budget': True, 'sessions': True}

    def command(self, req: Request) -> List[str]:
        return ['(mock provider: no process; answer from', str(req.spec.dir / 'mock.json'), 'or the schema)']

    def run(self, req: Request) -> AgentResult:
        started = time.monotonic()
        # HARNESS_MOCK_DELAY=<seconds> makes each answer take a while (to demo the UI's running state).
        time.sleep(float(os.environ.get('HARNESS_MOCK_DELAY') or 0))
        schema = json.loads(req.schema)
        fixture = req.spec.dir / 'mock.json'
        answer = None
        if fixture.is_file() and not req.resume:
            answer = json.loads(fixture.read_text())
            if schema_mod.validate(answer, schema):
                answer = None   # fixture written for another schema (e.g. ask/init): fall back
        if answer is None:
            answer = schema_mod.example(schema)
        session = req.resume or req.session_id or str(uuid.uuid4())
        raw = {'type': 'result', 'subtype': 'success', 'result': json.dumps(answer), 'structured_output': answer,
               'num_turns': 1, 'total_cost_usd': 0.0, 'session_id': session, '_session_id': session}
        (req.run_dir / f'{req.log_prefix}stdout.json').write_text(json.dumps(raw, indent=2))
        (req.run_dir / f'{req.log_prefix}stderr.txt').write_text('')
        return AgentResult(True, answer, json.dumps(answer), 0.0, 1, time.monotonic() - started, [], None, raw)
