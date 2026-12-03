"""POST /api/* : what each button in the UI does."""

from __future__ import annotations

import glob
import re
import shutil
from pathlib import Path

from harness import config, providers
from harness.core.agents import load_agent
from harness.paths import OUT_DIR, PROJECTS_DIR, RUNS_DIR
from harness.reporting import html_report
from harness.ui import data
from harness.ui.data import _read_json, project
from harness.ui.flow import FLOW_INPUT
from harness.ui.jobs import JOBS, JOBS_DIR, latest_ok, pipeline_job, run_argv, simple_job


def remove_project(p: dict) -> dict:
    """Takes a project off the app and deletes everything the harness made for it: its runs
    (logs and kept workspaces), reports, profile and job logs. The project's own folder is never touched."""
    name = p['name']
    if any(j.project == name and j.status == 'running' for j in JOBS.values()):
        raise ValueError(f'{name} has a job running: stop it first.')
    removed = 0
    for r in data.all_runs(name):
        d = (RUNS_DIR / r['id']).resolve()
        if d.parent == RUNS_DIR.resolve() and d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
            removed += 1
    reports = (OUT_DIR / name).resolve()
    if reports.parent == OUT_DIR.resolve() and reports.is_dir():
        shutil.rmtree(reports, ignore_errors=True)
    (PROJECTS_DIR / f'{name}.json').unlink(missing_ok=True)
    for job_id, job in list(JOBS.items()):
        if job.project == name:
            del JOBS[job_id]
    for log in JOBS_DIR.glob(f'{glob.escape(name)}--*.log'):
        log.unlink(missing_ok=True)
    config.update(lambda cfg: cfg.setdefault('ui', {}).update(
        projects=[x for x in cfg.get('ui', {}).get('projects', []) if x['name'] != name]))
    if OUT_DIR.is_dir():
        html_report.build_index()
    return {'runs_removed': removed}


def action(path: str, body: dict) -> dict:
    if path == '/api/projects/add':
        target = Path(str(body.get('target', ''))).expanduser().resolve()
        if not (target / 'pubspec.yaml').is_file():
            raise ValueError(f'Not a Flutter project (no pubspec.yaml): {target}')
        name = re.sub(r'[^\w.-]', '-', body.get('name') or target.name)

        def add(cfg):
            ui = cfg.setdefault('ui', {})
            ps = [p for p in ui.get('projects', []) if p['name'] != name]
            ui['projects'] = ps + [{'name': name, 'target': str(target)}]
        config.update(add)
        return {'name': name}
    if path == '/api/projects/remove':
        return remove_project(project(body['name']))
    if path == '/api/init':
        p = project(body['project'])
        argv = ['init', '--target', p['target'], '--name', p['name']]
        if body.get('force'):
            argv.append('--force')
        if body.get('provider'):
            argv += ['--provider', body['provider']]
        if body.get('flutter'):
            argv += ['--flutter', body['flutter']]
        return simple_job('init', f'Profile {p["name"]}', argv, p['name'], '01-flutter').to_dict()
    if path == '/api/run':
        p = project(body['project'])
        agent = load_agent(body['agent']).id
        opts = dict(body)
        if body.get('input') == 'auto':
            src = FLOW_INPUT.get(agent)
            opts['input'] = latest_ok(p['name'], src) if src else None
        if agent == '05-output-guard':
            if not opts.get('input'):
                raise ValueError('Choose the run the guard should check.')
            argv = ['run', 'guard', '--input', str(RUNS_DIR / opts['input'])]
            meta = _read_json(RUNS_DIR / opts['input'] / 'meta.json') or {}
            if not Path(meta.get('workspace') or '').is_dir():
                argv += ['--target', p['target']]   # that run's workspace is gone: check against the source
            if opts.get('provider'):
                argv += ['--provider', opts['provider']]
        else:
            argv = run_argv(p, agent, opts)
        return simple_job('run', f'{agent} on {p["name"]}', argv, p['name'], agent).to_dict()
    if path == '/api/pipeline':
        p = project(body['project'])
        if any(j.kind == 'pipeline' and j.project == p['name'] and j.status == 'running' for j in JOBS.values()):
            raise ValueError('The flow is already running for this project.')
        return pipeline_job(p, body).to_dict()
    if path == '/api/ask':
        agent = load_agent(body['agent']).id
        argv = ['ask', agent, str(body['question'])]
        if body.get('run'):
            argv += ['--run', str(RUNS_DIR / body['run'])]
        return simple_job('ask', f'Ask {agent}', argv, body.get('project'), agent).to_dict()
    if path == '/api/clean':
        what = body.get('what')
        if what not in ('workspaces', 'sdk', 'all'):
            raise ValueError('what: workspaces | sdk | all')
        argv = ['clean', what]
        if body.get('version'):
            argv += ['--version', str(body['version'])]
        if body.get('unused') is not None:
            argv += ['--unused', str(int(body['unused']))]
        data._sdk_cache['t'] = 0
        return simple_job('clean', f'Clean {what}', argv).to_dict()
    if path == '/api/setup/test':
        name = str(body['provider'])
        providers.load(name)
        return simple_job('setup', f'Test {name}', ['setup', '--test', name]).to_dict()
    if path == '/api/settings':
        def upd(cfg):
            if body.get('provider'):
                providers.load(body['provider'])
                cfg['provider'] = body['provider']
            if isinstance(body.get('cleanup'), dict):
                cfg['cleanup'] = {k: bool(v) for k, v in body['cleanup'].items() if k in ('workspace', 'sdk')}
        config.update(upd)
        return {}
    if path == '/api/job/stop':
        job = JOBS.get(body.get('id'))
        if not job:
            raise ValueError('unknown job')
        job.stop()
        return job.to_dict()
    raise LookupError(path)

