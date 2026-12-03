"""`run.py run <agent>`: one agent, one isolated run."""

from __future__ import annotations

import argparse
import json
import shlex
import uuid
from datetime import datetime
from pathlib import Path
from typing import Tuple

from harness import providers
from harness.collab import peers as ask
from harness.core.agents import AgentSpec, load_agent
from harness.core.prompt import load_profile, read_input, render
from harness.env import sdk, workspace
from harness.env.cleanup import changed_files, cleanup_after_run
from harness.paths import ROOT, RUNS_DIR
from harness.reporting import html_report as report

GUARD_AGENT = '05-output-guard'


def new_run_dir(suffix: str) -> Tuple[str, Path]:
    """runs/<timestamp>-<suffix>, unique even when two runs start in the same second."""
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    for n in range(1, 1000):
        run_id = f'{stamp}-{suffix}' if n == 1 else f'{stamp}.{n}-{suffix}'
        try:
            (RUNS_DIR / run_id).mkdir(parents=True)
            return run_id, RUNS_DIR / run_id
        except FileExistsError:
            continue
    raise SystemExit('could not create a run folder')


def cmd_run(args: argparse.Namespace) -> int:
    spec: AgentSpec = load_agent(args.agent)
    # No --profile: use projects/<target folder>.json if `run.py init` made one.
    if not args.profile and args.target:
        guess = ROOT / 'projects' / f'{Path(args.target).resolve().name}.json'
        if guess.is_file():
            args.profile = str(guess)
            print(f'[{spec.id}] using profile {guess.relative_to(ROOT)}')
    profile = load_profile(args.profile)
    # Still no pinned SDK: detect it from the project, so code-running agents
    # never fall back to whatever `flutter` happens to be on this machine.
    if args.target and not profile.get('flutter_version') and not profile.get('path') \
            and (Path(args.target) / 'pubspec.yaml').is_file():
        found = sdk.detect(Path(args.target))
        if found['version']:
            profile['flutter_version'] = found['version']
            print(f'[{spec.id}] Flutter {found["version"]} from {found["source"]}')
    if args.flutter:
        profile['flutter_version'] = args.flutter
        print(f'[{spec.id}] Flutter {args.flutter} (from --flutter; downloaded if missing)')
    input_text, input_dirs, input_workspace = read_input(args.input)

    provider = providers.load(args.provider or spec.provider)
    caps = provider.capabilities()
    mode = 'copy' if args.copy else ('in-place' if args.in_place else spec.workspace)
    forced_copy = False
    if mode == 'in-place' and not caps['permissions'] and not args.in_place:
        # This AI agent can't be stopped from writing, so it never runs on the
        # original source: give it a clone (no setup needed for read-only work).
        mode, forced_copy = 'copy', True
        print(f'[{spec.id}] {provider.name} cannot enforce read-only tools: working on a clone of the source')
    if mode == 'from-input':
        # The guard checks a run inside the very workspace that run produced,
        # so its re-runs see the same code and the same diff.
        mode = 'in-place'
        if input_workspace and not args.target:
            args.target = str(input_workspace)
    if not args.target:
        raise SystemExit('--target is required. (A guard checks a run inside that run\'s workspace; if it was '
                         'removed after the run, re-run that agent with --keep-workspace, or pass --target.)')
    target = Path(args.target).resolve()
    if not target.is_dir():
        raise SystemExit(f'Target not found: {target}')

    run_id, run_dir = new_run_dir(spec.id)
    print(f'[{spec.id}] run id: {run_id}', flush=True)   # read by the desktop UI

    prompt = render(spec.task_template, {
        'task': args.task or spec.default_task,
        'input': input_text,
        'profile': json.dumps(profile, indent=2, ensure_ascii=False) if profile else '(no project profile)',
        'skills': ', '.join(spec.qualified_skills()),
    })

    # The pinned SDK is already first on PATH. Say so, or the agent tries
    # `export PATH=...` / absolute SDK paths, which the permission rules refuse.
    peers, env = {}, workspace.profile_env(profile)
    if profile.get('flutter_version') or profile.get('path') or profile.get('env'):
        prompt += ('\n\n## Environment\nThe harness already put ' + ', '.join(workspace.sdk_paths(profile)) +
                   (f' (Flutter {profile["flutter_version"]})' if profile.get('flutter_version') else '') +
                   ' first on PATH' + (' and set ' + ', '.join(f'{k}={v}' for k, v in (profile.get('env') or {}).items())
                                      if profile.get('env') else '') +
                   '. Run `flutter` and `dart` directly by name. Never prefix commands with `export`/`cd`, chain them '
                   'with `;`/`&&`, or call SDK binaries by absolute path: those forms are refused by the permission rules.')

    # Agents with an "ask" block may question peers' finished runs mid-run.
    allowed = list(spec.allowed_tools)
    if spec.ask:
        overrides = dict(p.split('=', 1) for p in (args.peer or []))
        peers = ask.resolve_peers(spec.ask.get('can_ask', []), overrides)
        prompt += '\n\n' + ask.prompt_section(spec, peers)
        allowed.append(ask.allowed_tool())
        env.update({ask.ENV_ASKER: str(run_dir), ask.ENV_PEERS: json.dumps(peers)})
    (run_dir / 'prompt.md').write_text(prompt)

    version = profile.get('flutter_version')
    lock = None if args.dry_run or not version else sdk.acquire(version)
    cwd = None
    try:
        if args.workspace:
            cwd = Path(args.workspace).resolve()
        elif args.dry_run:
            cwd = target if mode == 'in-place' else run_dir / 'workspace'
        else:
            print(f'[{spec.id}] preparing workspace ({mode})')
            cwd = workspace.prepare(target, run_dir, mode, args.ref, profile.get('setup', []), args.skip_setup or forced_copy, env)

        if cwd != target:
            # Without this the agent may follow paths from its input (e.g. the
            # target in a previous run's meta.json) and touch the original source.
            prompt += (f'\n\n## Workspace\nYour working directory is {cwd}, a disposable copy of {target}. '
                       'Use paths relative to your working directory for everything you read, build, install '
                       f'or write. Never read build outputs from, or write anything into, {target}.')
            (run_dir / 'prompt.md').write_text(prompt)

        session_id = str(uuid.uuid4())
        req = providers.Request(spec=spec, prompt=prompt, cwd=cwd, run_dir=run_dir,
                                schema=spec.schema_file.read_text(), allowed_tools=allowed,
                                disallowed_tools=list(spec.disallowed_tools), model=args.model, budget=args.budget,
                                max_turns=spec.max_turns, add_dirs=input_dirs, env=env, timeout=spec.timeout_sec,
                                session_id=session_id)
        cmd = provider.command(req)
        # The prompt is long: show it as a reference to prompt.md; quote everything else as is.
        printable = ' '.join('"$(cat prompt.md)"' if c == req.prompt else shlex.quote(c) for c in cmd)
        (run_dir / 'command.sh').write_text(f'cd {shlex.quote(str(cwd))}\n{printable}\n')

        meta = {'run_id': run_id, 'agent': spec.id, 'target': str(target), 'workspace': str(cwd),
                'task': args.task or spec.default_task, 'model': args.model or spec.model,
                'skills': spec.qualified_skills(), 'session_id': session_id, 'peers': peers,
                'provider': provider.name, 'provider_verified': provider.verified, 'capabilities': caps,
                'schema': json.loads(spec.schema_file.read_text())}
        (run_dir / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))

        if args.dry_run:
            print(f'[{spec.id}] dry run, nothing executed. Files in {run_dir}')
            print((run_dir / 'command.sh').read_text())
            return 0

        print(f'[{spec.id}] running {spec.name} with {provider.name} '
              f'(model={meta["model"]}, skills={",".join(meta["skills"])})')
        if not provider.verified:
            print(f'[{spec.id}] note: the "{provider.name}" config is unverified; check the report closely')
        result = providers.execute(provider, req)
        if result.structured is not None:
            (run_dir / 'output.json').write_text(json.dumps(result.structured, indent=2, ensure_ascii=False))
        meta.update({'ok': result.ok, 'error': result.error, 'cost_usd': result.cost_usd,
                     'turns': result.turns, 'duration_sec': round(result.duration_sec, 1),
                     'permission_denials': result.permission_denials,
                     'session_id': result.raw.get('_session_id') or session_id})
        changes = changed_files(cwd, target)
        if changes is not None:
            meta['changed_files'] = changes
            if changes and not req.writes:
                meta['unexpected_changes'] = changes
                print(f'[{spec.id}] WARNING: read-only agent changed {len(changes)} file(s) in its workspace')
        (run_dir / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))

        status = 'OK' if result.ok else f'FAILED: {result.error}'
        print(f'[{spec.id}] {status} | {result.turns} turns | ${result.cost_usd:.3f} | {result.duration_sec:.0f}s')
        qlog = run_dir / 'questions.jsonl'
        if qlog.exists():
            meta['questions_asked'] = len(qlog.read_text().splitlines())
            (run_dir / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))
            print(f'[{spec.id}] asked {meta["questions_asked"]} question(s) (see questions.jsonl)')
        if result.permission_denials:
            print(f'[{spec.id}] {len(result.permission_denials)} tool call(s) refused by the harness (see meta.json)')
        if result.structured is not None:
            print(json.dumps(result.structured, indent=2, ensure_ascii=False))
        print(f'[{spec.id}] run folder: {run_dir}')
        # The guard's verdict goes into the checked step's flow report; it needs no page of its own.
        if spec.id != GUARD_AGENT:
            print(f'[{spec.id}] report: {report.build(run_dir)}')
        return 0 if result.ok else 1
    finally:
        if not args.dry_run:
            sdk.release(lock)
            cleanup_after_run(spec.id, run_dir, cwd, own_workspace=not args.workspace and mode == 'copy',
                              version=version, keep_workspace=args.keep_workspace, keep_sdk=args.keep_sdk)

