"""Read-only views of harness state for the UI: projects, runs, SDKs, providers, agents."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from harness import config, providers
from harness.core.agents import list_agents
from harness.env import sdk
from harness.paths import OUT_DIR, PROJECTS_DIR, RUNS_DIR
from harness.providers.base import CAPABILITIES
from harness.ui.flow import FLOW, FLOW_INPUT, FLOW_TASKS


def projects() -> List[dict]:
    rows = []
    for p in (config.load().get('ui') or {}).get('projects', []):
        target = Path(p['target']).expanduser()
        profile = PROJECTS_DIR / f'{p["name"]}.json'
        version, source = None, None
        if profile.is_file():
            try:
                version, source = json.loads(profile.read_text()).get('flutter_version'), 'profile'
            except ValueError:
                pass
        if not version and (target / 'pubspec.yaml').is_file():
            found = sdk.detect(target)
            version, source = found['version'], found['source']
        rows.append({'name': p['name'], 'target': str(target), 'exists': (target / 'pubspec.yaml').is_file(),
                     'profile': profile.is_file(), 'flutter_version': version, 'version_source': source})
    return rows


def project(name: str) -> dict:
    for p in projects():
        if p['name'] == name:
            return p
    raise ValueError(f'unknown project {name}')


def _read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _jsonl(path: Path) -> List[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def _count_by(rows: List[dict], key: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for r in rows:
        out[r.get(key, '?')] = out.get(r.get(key, '?'), 0) + 1
    return out


def _project_of(meta: dict) -> str:
    """A guard run's target is the checked run's workspace: report the original project."""
    t = Path(meta.get('target') or '')
    try:
        rel = t.relative_to(RUNS_DIR)
        parent = _read_json(RUNS_DIR / rel.parts[0] / 'meta.json') or {}
        return Path(parent.get('target') or '').name
    except (ValueError, IndexError):
        return t.name


def _checked_run(meta: dict) -> Optional[str]:
    """For a guard run: the run it checked (its input)."""
    t = Path(meta.get('target') or '')
    try:
        return t.relative_to(RUNS_DIR).parts[0]
    except (ValueError, IndexError):
        return None


def _report_url(run_id: str) -> Optional[str]:
    for rep in OUT_DIR.glob(f'*/{run_id}/report.html'):
        return '/out/' + rep.relative_to(OUT_DIR).as_posix()
    return None


def run_summary(d: Path) -> Optional[dict]:
    meta = _read_json(d / 'meta.json')
    if meta is None:
        return None
    running = 'ok' not in meta
    from harness.ui.jobs import JOBS   # jobs imports this module
    alive = running and any(d.name in (j.run_ids or []) and j.status == 'running' for j in JOBS.values())
    status = 'ok' if meta.get('ok') else ('running' if alive else ('interrupted' if running else 'failed'))
    out = _read_json(d / 'output.json')
    headline = ''
    if isinstance(out, dict):
        headline = str(out.get('summary') or out.get('verdict') or out.get('headline') or '')[:220]
    ws = Path(meta.get('workspace') or '')
    return {
        'id': d.name, 'agent': meta.get('agent'), 'project': _project_of(meta), 'status': status,
        'error': meta.get('error'), 'task': meta.get('task'), 'model': meta.get('model'),
        'provider': meta.get('provider'), 'cost_usd': meta.get('cost_usd'), 'turns': meta.get('turns'),
        'duration_sec': meta.get('duration_sec'), 'questions': len(_jsonl(d / 'questions.jsonl')),
        'asked': _count_by(_jsonl(d / 'questions.jsonl'), 'to'),
        'answers': len(_jsonl(d / 'answers.jsonl')),
        'workspace': 'kept' if ws.is_dir() and RUNS_DIR in ws.parents else (
            'source (read-only)' if ws.is_dir() else 'deleted'),
        'askable': bool(meta.get('ok') and meta.get('session_id') and ws.is_dir()),
        'checked_run': _checked_run(meta) if meta.get('agent') == '05-output-guard' else None,
        'verdict': (out or {}).get('verdict') if isinstance(out, dict) else None,
        'headline': headline, 'report': _report_url(d.name),
        'time': datetime.strptime(d.name[:15], '%Y%m%d-%H%M%S').isoformat() if re.match(r'\d{8}-\d{6}', d.name) else '',
    }


def all_runs(project_name: Optional[str] = None) -> List[dict]:
    if not RUNS_DIR.is_dir():
        return []
    rows = []
    for d in sorted(RUNS_DIR.iterdir(), reverse=True):
        if d.is_dir() and not d.name.startswith('.'):
            s = run_summary(d)
            if s and (not project_name or s['project'] == project_name):
                rows.append(s)
    return rows


def run_detail(run_id: str) -> dict:
    d = RUNS_DIR / run_id
    if not re.fullmatch(r'[\w.-]+', run_id) or not (d / 'meta.json').is_file():
        raise ValueError('unknown run')
    meta = _read_json(d / 'meta.json') or {}
    meta.pop('schema', None)
    return {'summary': run_summary(d), 'meta': meta, 'output': _read_json(d / 'output.json'),
            'questions': _jsonl(d / 'questions.jsonl'), 'answers': _jsonl(d / 'answers.jsonl'),
            'files': sorted(p.name for p in d.iterdir() if p.is_file())}


_sdk_cache = {'t': 0.0, 'rows': []}


def sdk_rows() -> List[dict]:
    if time.time() - _sdk_cache['t'] > 60:
        rows = []
        for r in sdk.cached():
            rows.append({'version': r['version'], 'path': str(r['path']), 'size': r['size'],
                         'last_used': r['last_used'], 'in_use': sdk.in_use(r['version']), 'harness': True})
        for d in sdk._search_dirs():
            d = Path(d)
            if d.is_dir() and not sdk.in_cache(d) and (d / 'bin').is_dir():
                try:
                    v = sdk.sdk_version(d)
                except Exception:
                    v = '?'
                rows.append({'version': v, 'path': str(d), 'size': None, 'last_used': None,
                             'in_use': False, 'harness': False})
        _sdk_cache.update(t=time.time(), rows=rows)
    return _sdk_cache['rows']


UI_HIDDEN_PROVIDERS = ('mock',)


def flow_reports(project: Optional[str]) -> List[dict]:
    """Final flow reports of a project, newest first (written by harness/reporting/flow_report.py)."""
    if not project:
        return []
    rows = []
    for f in sorted((OUT_DIR / project).glob('flow-*/summary.json'), reverse=True):
        summary = _read_json(f)
        if summary:
            base = '/out/' + f.parent.relative_to(OUT_DIR).as_posix()
            rows.append({**summary, 'url': f'{base}/report.html', 'base': base})
    return rows


def provider_rows() -> List[dict]:
    rows = []
    default = providers.default_name()
    # mock is for CLI tests only (`run.py ... --provider mock`); the app lists real AI agents.
    for name in sorted((n for n in providers.configs() if n not in UI_HIDDEN_PROVIDERS), key=lambda n: (n != 'claude-code', n)):
        p = providers.load(name)
        rows.append({'name': name, 'label': p.label, 'installed': p.available(), 'verified': p.verified,
                     'default': name == default, 'capabilities': p.capabilities()})
    return rows


def agent_rows() -> List[dict]:
    rows = []
    for a in list_agents():
        rows.append({'id': a.id, 'name': a.name, 'description': a.description, 'model': a.model,
                     'max_budget_usd': a.max_budget_usd, 'skills': a.skills, 'workspace': a.workspace,
                     'allowed_tools': a.allowed_tools, 'ask': a.ask, 'default_task': a.default_task,
                     'flow_task': FLOW_TASKS.get(a.id, a.default_task)})
    return rows


def state() -> dict:
    from harness.ui.jobs import JOBS
    cfg = config.load()
    cleanup = {'workspace': True, 'sdk': True, **(cfg.get('cleanup') or {})}
    return {'projects': projects(), 'agents': agent_rows(), 'flow': FLOW, 'flow_input': FLOW_INPUT,
            'providers': provider_rows(), 'capabilities': CAPABILITIES, 'cleanup': cleanup,
            'jobs': [j.to_dict() for j in sorted(JOBS.values(), key=lambda j: -j.started)],
            'sdk_cache_dir': str(sdk.CACHE)}

