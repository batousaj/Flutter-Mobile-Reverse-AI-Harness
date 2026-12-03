"""Lets one agent question another agent's finished run.

How it works:
  * Every run is saved as a Claude Code session (its id is in meta.json).
  * `run.py ask <agent> "<question>"` resumes a *fork* of that agent's session
    inside the workspace it used, so the answering agent still remembers the
    code it read. It answers read-only, as JSON, and exits.
  * An agent whose agent.json has an "ask" block is told about this command in
    its prompt and is allowed to run it with Bash, so it can ask mid-run.

Guard rails: only peers listed in "can_ask", at most "max_questions" per run,
a budget per answer, and an answering agent can never ask further (no loops).
Every question/answer is logged to questions.jsonl in the asker's run folder
and answers.jsonl in the peer's run folder, so the output guard can audit it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

from harness.core.agents import load_agent
from harness.paths import RUN_PY, RUNS_DIR


ENV_ASKER = 'HARNESS_ASKER_RUN'   # run folder of the agent that is asking
ENV_PEERS = 'HARNESS_PEERS'       # {"06-screen-inventory": "/abs/runs/<id>", ...}
ENV_ANSWERING = 'HARNESS_ANSWERING'

READ_ONLY_TOOLS = ['Skill', 'Read', 'Grep', 'Glob']

ANSWER_SCHEMA = {
    'type': 'object',
    'properties': {
        'answer': {'type': 'string'},
        'evidence': {'type': 'array', 'items': {'type': 'string'}},
        'confidence': {'enum': ['high', 'medium', 'low']},
        'not_known': {'type': 'boolean'},
    },
    'required': ['answer', 'evidence', 'confidence', 'not_known'],
}

ANSWER_PROMPT = """## Question from another agent
Agent `{asker}` is working on: {asker_task}

It asks you:
> {question}

Answer from what you already learned in this session. You may Read/Grep/Glob
to confirm, but do not build, run or change anything. Cite `path:line` in
`evidence`. If you don't know and can't find out quickly, set `not_known` to
true instead of guessing. Answer with the JSON object required by the schema.
"""


def latest_run(agent_id: str) -> Optional[Path]:
    """Most recent successful run of an agent that has a resumable session."""
    if not RUNS_DIR.is_dir():
        return None
    for d in sorted(RUNS_DIR.iterdir(), reverse=True):
        meta = d / 'meta.json'
        if d.name.endswith(agent_id) and meta.exists():
            m = json.loads(meta.read_text())
            if m.get('ok') and m.get('session_id'):
                return d
    return None


def resolve_peers(can_ask, overrides: Dict[str, str]) -> Dict[str, str]:
    peers = {}
    for q in can_ask:
        agent_id = load_agent(q).id
        given = overrides.get(q) or overrides.get(agent_id)
        run = Path(given).resolve() if given else latest_run(agent_id)
        if run:
            peers[agent_id] = str(run)
    return peers


def prompt_section(spec, peers: Dict[str, str]) -> str:
    cfg = spec.ask or {}
    lines = [
        '## Asking other agents',
        'When information you need is missing or uncertain, ask the agent that owns it '
        'instead of guessing. Each answer is JSON with `answer`, `evidence`, `confidence`, `not_known`.',
        f'You may ask at most {cfg.get("max_questions", 5)} questions in total; ask specific, '
        'self-contained questions (one topic each).',
        '',
        'Command (run it with Bash, exactly this form):',
        f'    python3 {RUN_PY} ask <agent> "<question>"',
        '',
        'Agents you can ask:',
    ]
    for agent_id, run in peers.items():
        peer = load_agent(agent_id)
        lines.append(f'- `{agent_id}` ({peer.name}): {peer.description} (run {Path(run).name})')
    if not peers:
        lines.append('- (none available: no finished run with a session; work from your input only)')
    lines.append('Record every question you asked, and how you used the answer, in your output.')
    return '\n'.join(lines)


def allowed_tool() -> str:
    return f'Bash(python3 {RUN_PY} ask *)'


def _fail(msg: str) -> int:
    print(json.dumps({'error': msg}, ensure_ascii=False))
    return 2
