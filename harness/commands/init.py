"""`run.py init`: detect the pinned Flutter, provide that SDK, let agent 01 write the project profile."""

from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path

from harness import providers
from harness.core.agents import load_agent
from harness.core.prompt import render
from harness.env import sdk, workspace
from harness.env.cleanup import cleanup_after_run
from harness.paths import ROOT
from harness.reporting import html_report as report


from harness.commands.run import new_run_dir


INIT_TASK = """Write the harness project profile for this Flutter project. Invoke your skill
{plugin}:project-profiling first and follow it. Do not change any file.

Facts already established by the harness (code, not guesses):
- Flutter version: {version} (from {source}: {evidence})
- SDK on PATH: {sdk}
- Host OS: {os}"""


def cmd_init(args: argparse.Namespace) -> int:
    """Detect the pinned Flutter, provide that SDK, and let agent 01 write projects/<name>.json."""
    import platform
    target = Path(args.target).resolve()
    if not (target / 'pubspec.yaml').is_file():
        raise SystemExit(f'Not a Flutter project (no pubspec.yaml): {target}')
    name = args.name or target.name

    found = sdk.detect(target)
    version = args.flutter or found['version']
    if not version:
        raise SystemExit('No Flutter version pinned in the project; pass --flutter <version>.')
    print(f'[init] Flutter {version}  ({found["source"] or "--flutter"}: {found["evidence"]})')
    sdk_dir = sdk.ensure(version, install=not args.no_install)
    print(f'[init] SDK: {sdk_dir}')

    spec = load_agent('01')
    run_id, run_dir = new_run_dir(f'{spec.id}-init')
    print(f'[init] run id: {run_id}', flush=True)
    task = INIT_TASK.format(version=version, source=found['source'] or '--flutter', evidence=found['evidence'],
                            sdk=sdk_dir / 'bin', os=platform.system(), plugin=spec.plugin_name)
    prompt = render(spec.task_template, {'task': task, 'input': '(none)', 'profile': '(no profile yet: you are writing it)',
                                          'skills': ', '.join(spec.qualified_skills())})
    (run_dir / 'prompt.md').write_text(prompt)
    schema = (spec.dir / 'profile.schema.json').read_text()
    session_id = str(uuid.uuid4())
    # Read-only and in place: profiling never needs a clone and never changes the source.
    provider = providers.load(args.provider or spec.provider)
    env = {'PATH': os.pathsep.join([str(sdk_dir / 'bin'), os.environ.get('PATH', '')])}
    cwd = target
    if not provider.capabilities()['permissions']:
        # Can't enforce read-only: profile a throwaway clone, never the source itself.
        cwd = workspace.prepare(target, run_dir, 'copy', 'HEAD', [], True)
        print(f'[init] {provider.name} cannot enforce read-only tools: reading a clone')
    req = providers.Request(spec=spec, prompt=prompt, cwd=cwd, run_dir=run_dir, schema=schema,
                            allowed_tools=['Skill', 'Read', 'Grep', 'Glob'], disallowed_tools=[],
                            model=args.model, budget=args.budget or 1.5, max_turns=30, env=env, timeout=1200,
                            session_id=session_id)
    meta = {'run_id': run_id, 'agent': spec.id, 'target': str(target), 'workspace': str(target),
            'task': task, 'model': args.model or spec.model, 'skills': spec.qualified_skills(),
            'session_id': session_id, 'provider': provider.name, 'capabilities': provider.capabilities(),
            'schema': json.loads(schema)}
    (run_dir / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f'[init] agent {spec.id} is reading the project config ...')
    result = providers.execute(provider, req)
    meta.update({'ok': result.ok, 'error': result.error, 'cost_usd': result.cost_usd, 'turns': result.turns,
                 'duration_sec': round(result.duration_sec, 1), 'permission_denials': result.permission_denials})
    (run_dir / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    if result.structured is not None:
        (run_dir / 'output.json').write_text(json.dumps(result.structured, indent=2, ensure_ascii=False))
    print(f'[init] report: {report.build(run_dir)}')
    if not result.ok:
        print(f'[init] FAILED: {result.error}')
        return 1

    o = result.structured
    profile = {'name': name, 'stack': 'flutter', 'flutter_version': version, 'env': o.get('env') or {},
               'setup': o['setup'], 'checks': o['checks'], 'integration': o['integration'], 'build': o['build'],
               'notes': o['notes'], 'generated_by': run_id}
    device = sdk.default_ios_simulator() if profile['build'].get('ios_simulator') else ''
    for part in ('build', 'integration'):
        if not profile[part].get('device'):
            profile[part]['device'] = device
    out = ROOT / 'projects' / f'{name}.json'
    if out.exists() and not args.force:
        out = out.with_suffix('.new.json')
    out.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + '\n')
    print(f'[init] profile written: {out}  | {result.turns} turns | ${result.cost_usd:.2f} | {result.duration_sec:.0f}s')
    if o.get('flutter_version_conflict'):
        print(f'[init] version conflict reported: {o["flutter_version_conflict"]}')
    for q in o.get('open_questions') or []:
        print(f'[init] open question: {q}')
    cleanup_after_run('init', run_dir, None, own_workspace=cwd != target, version=version,
                      keep_workspace=True, keep_sdk=args.keep_sdk)
    return 0

