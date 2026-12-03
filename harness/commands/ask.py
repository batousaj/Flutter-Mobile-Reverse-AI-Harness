"""`run.py ask <agent> "<question>"`: question a finished run (see harness/collab/peers.py)."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from harness.collab.peers import (ANSWER_PROMPT, ANSWER_SCHEMA, ENV_ANSWERING, ENV_ASKER, ENV_PEERS,
                                  READ_ONLY_TOOLS, _fail, latest_run)
from harness.core.agents import load_agent


def cmd_ask(args) -> int:
    if os.environ.get(ENV_ANSWERING):
        return _fail('An agent that is answering a question cannot ask further questions.')

    peer = load_agent(args.agent)
    asker_run = Path(os.environ[ENV_ASKER]) if os.environ.get(ENV_ASKER) else None
    asker_name, asker_task, budget = 'human', '(asked from the terminal)', 0.5

    if asker_run:
        asker_meta = json.loads((asker_run / 'meta.json').read_text())
        asker = load_agent(asker_meta['agent'])
        cfg = asker.ask or {}
        allowed = {load_agent(a).id for a in cfg.get('can_ask', [])}
        if peer.id not in allowed:
            return _fail(f'{asker.id} may not ask {peer.id}. Allowed: {", ".join(sorted(allowed))}')
        log = asker_run / 'questions.jsonl'
        asked = len(log.read_text().splitlines()) if log.exists() else 0
        if asked >= int(cfg.get('max_questions', 5)):
            return _fail(f'Question limit reached ({asked}). Continue with what you have and list the gap in your output.')
        asker_name, asker_task = asker.id, asker_meta.get('task', '')
        budget = float(cfg.get('answer_budget_usd', 0.5))

    peers = json.loads(os.environ.get(ENV_PEERS, '{}'))
    run_dir = Path(args.run).resolve() if args.run else (
        Path(peers[peer.id]) if peer.id in peers else latest_run(peer.id))
    if not run_dir or not (run_dir / 'meta.json').exists():
        return _fail(f'No finished run of {peer.id} to ask. Run it first.')
    meta = json.loads((run_dir / 'meta.json').read_text())
    cwd = Path(meta['workspace'])
    if not cwd.is_dir():
        return _fail(f'Workspace of {run_dir.name} was removed after that run, so its session cannot be resumed. '
                     f'Re-run that agent with --keep-workspace to make it askable.')

    # The peer answers with the same AI agent that produced its run.
    from harness import providers
    provider = providers.load(meta.get('provider'))
    prompt = ANSWER_PROMPT.format(asker=asker_name, asker_task=asker_task, question=args.question)
    resume = meta.get('session_id') if provider.capabilities().get('sessions') else None
    if not resume:
        # No resumable session: give a fresh session the run's own task and answer as memory.
        out = run_dir / 'output.json'
        prompt = (f'## What you did earlier\nYou are agent `{peer.id}`. In an earlier run you were asked:\n> '
                  f'{meta.get("task", "")}\n\nYour answer then was:\n```json\n'
                  f'{out.read_text() if out.exists() else "(no answer saved)"}\n```\n\n' + prompt)
    n = len(list(run_dir.glob('ask-*stdout.json'))) + 1
    req = providers.Request(spec=peer, prompt=prompt, cwd=cwd, run_dir=run_dir, schema=json.dumps(ANSWER_SCHEMA),
                            allowed_tools=READ_ONLY_TOOLS, disallowed_tools=[], budget=args.budget or budget,
                            model=meta.get('model'),   # answer with the model that did the run
                            max_turns=15, env={ENV_ANSWERING: '1'}, timeout=600, resume=resume,
                            log_prefix=f'ask-{n:02d}-')
    print(f'[ask] {asker_name} -> {peer.id} ({run_dir.name}, {provider.name}, '
          f'{"resumed session" if resume else "replayed output"}) ...', file=sys.stderr)
    result = providers.execute(provider, req)

    record = {
        'time': datetime.now().isoformat(timespec='seconds'),
        'from': asker_name, 'to': peer.id, 'peer_run': run_dir.name,
        'question': args.question, 'answer': result.structured, 'ok': result.ok,
        'provider': provider.name, 'mode': 'resume' if resume else 'replay',
        'error': result.error, 'cost_usd': result.cost_usd, 'turns': result.turns,
        'duration_sec': round(result.duration_sec, 1),
    }
    line = json.dumps(record, ensure_ascii=False) + '\n'
    with (run_dir / 'answers.jsonl').open('a') as fh:
        fh.write(line)
    if asker_run:
        with (asker_run / 'questions.jsonl').open('a') as fh:
            fh.write(line)

    if not result.ok:
        return _fail(f'{peer.id} could not answer: {result.error}')
    print(json.dumps(result.structured, indent=2, ensure_ascii=False))
    return 0

