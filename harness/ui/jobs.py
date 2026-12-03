"""Jobs: every UI action runs `run.py <command>` as a subprocess and streams its log."""

from __future__ import annotations

import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional

from harness import config
from harness.core.agents import load_agent
from harness.paths import OUT_DIR, ROOT, RUN_PY, RUNS_DIR
from harness.reporting import flow_report
from harness.ui.data import _read_json, all_runs
from harness.ui.flow import FLOW, FLOW_INPUT, FLOW_TASKS

JOBS_DIR = RUNS_DIR / '.ui-jobs'
WIN = os.name == 'nt'


class Job:
    def __init__(self, kind: str, title: str, project: Optional[str] = None):
        self.id = datetime.now().strftime('%H%M%S') + '-' + secrets.token_hex(2)
        self.kind, self.title, self.project = kind, title, project
        self.status = 'running'
        self.started, self.ended = time.time(), None
        # the project is in the name so removing a project can delete its logs from earlier sessions too
        self.log = JOBS_DIR / f'{project or "_harness"}--{self.id}.log'
        self.proc: Optional[subprocess.Popen] = None
        self.stop_requested = False
        self.run_ids: List[str] = []
        self.steps: List[dict] = []     # pipeline only
        self.agent: Optional[str] = None
        self.report: Optional[str] = None   # pipeline only: URL of the final flow report

    def to_dict(self) -> dict:
        return {'id': self.id, 'kind': self.kind, 'title': self.title, 'project': self.project,
                'status': self.status, 'started': self.started, 'ended': self.ended,
                'run_ids': self.run_ids, 'steps': self.steps, 'agent': self.agent, 'report': self.report}

    def write(self, text: str) -> None:
        with self.log.open('a') as fh:
            fh.write(text)

    def exec(self, argv: List[str], even_if_stopped: bool = False) -> int:
        """Runs `python3 run.py <argv>`, streaming its output into the job log."""
        if self.stop_requested and not even_if_stopped:
            return 130
        self.write(f'\n$ run.py {" ".join(argv)}\n')
        env = {**os.environ, 'PYTHONUNBUFFERED': '1'}
        kw = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {'start_new_session': True}
        with self.log.open('a') as fh:
            self.proc = subprocess.Popen([sys.executable, '-u', str(RUN_PY), *argv], cwd=str(ROOT),
                                         stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, **kw)
            code = self.proc.wait()
        self.proc = None
        return code

    def new_run_ids(self, since: int) -> List[str]:
        text = self.log.read_text()[since:]
        return re.findall(r'\] run id: (\S+)', text)

    def stop(self) -> None:
        self.stop_requested = True
        p = self.proc
        if not p:
            return
        try:
            # SIGINT first: the harness's `finally` releases the SDK lock and cleans up.
            if WIN:
                p.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(p.pid, signal.SIGINT)
        except (OSError, ProcessLookupError):
            return

        def hard_kill():
            time.sleep(15)
            if p.poll() is None:
                try:
                    p.kill() if WIN else os.killpg(p.pid, signal.SIGKILL)
                except (OSError, ProcessLookupError):
                    pass
        threading.Thread(target=hard_kill, daemon=True).start()


JOBS: Dict[str, Job] = {}


def start_job(job: Job, body) -> Job:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    job.log.write_text(f'[ui] {job.title}\n')
    JOBS[job.id] = job

    def runner():
        try:
            ok = body(job)
            job.status = 'stopped' if job.stop_requested else ('ok' if ok else 'failed')
        except Exception as e:  # report, never crash the server
            job.write(f'\n[ui] error: {e}\n')
            job.status = 'failed'
        job.ended = time.time()
        job.write(f'\n[ui] job {job.status}\n')
    threading.Thread(target=runner, daemon=True).start()
    return job


def simple_job(kind: str, title: str, argv: List[str], project_name: Optional[str] = None,
               agent: Optional[str] = None) -> Job:
    def body(job: Job) -> bool:
        start = job.log.stat().st_size
        code = job.exec(argv)
        job.run_ids += job.new_run_ids(start)
        return code == 0
    job = Job(kind, title, project_name)
    job.agent = agent
    return start_job(job, body)


def run_argv(p: dict, agent: str, opts: dict) -> List[str]:
    argv = ['run', agent, '--target', p['target']]
    for key, flag in (('task', '--task'), ('model', '--model'), ('provider', '--provider'), ('flutter', '--flutter')):
        if opts.get(key):
            argv += [flag, str(opts[key])]
    if opts.get('budget'):
        argv += ['--budget', str(float(opts['budget']))]
    if opts.get('input'):
        argv += ['--input', str(RUNS_DIR / opts['input']) if re.fullmatch(r'[\w.-]+', opts['input']) else opts['input']]
    for peer in opts.get('peers') or []:
        argv += ['--peer', peer]
    if opts.get('keep_workspace'):
        argv.append('--keep-workspace')
    if opts.get('skip_setup'):
        argv.append('--skip-setup')
    if opts.get('keep_sdk'):
        argv.append('--keep-sdk')
    return argv


def latest_ok(project_name: str, agent: str) -> Optional[str]:
    for r in all_runs(project_name):
        if r['agent'] == agent and r['status'] == 'ok':
            return r['id']
    return None


def pipeline_job(p: dict, opts: dict) -> Job:
    tasks = opts.get('tasks') or {}
    guard = opts.get('guard', True)
    steps = [{'agent': a, 'status': 'waiting', 'run': None, 'guard': 'waiting' if guard else 'off',
              'guard_run': None} for a in FLOW]

    def steps_body(job: Job) -> bool:
        made: Dict[str, str] = {}
        for step in job.steps:
            agent = step['agent']
            src = FLOW_INPUT.get(agent)
            o = {k: opts.get(k) for k in ('model', 'provider', 'skip_setup')}
            o['task'] = tasks.get(agent) or FLOW_TASKS[agent]
            o['input'] = made.get(src) if src else None
            # Keep every workspace while the flow runs: later steps ask 04/06,
            # and the guard checks each run inside its own workspace.
            o['keep_workspace'] = True
            o['keep_sdk'] = True      # one SDK for the whole flow, cleaned once at the end
            spec = load_agent(agent)
            o['peers'] = [f'{a}={RUNS_DIR / made[a]}' for a in (spec.ask or {}).get('can_ask', []) if a in made]
            step['status'] = 'running'
            start = job.log.stat().st_size
            code = job.exec(run_argv(p, agent, o))
            ids = job.new_run_ids(start)
            job.run_ids += ids
            step['run'] = ids[0] if ids else None
            if job.stop_requested:
                step['status'] = 'stopped'
                return False
            if code != 0 or not ids:
                step['status'] = 'failed'
                job.write(f'\n[ui] {agent} failed; the flow stops here.\n')
                return False
            step['status'] = 'ok'
            made[agent] = ids[0]
            if guard:
                step['guard'] = 'running'
                gargv = ['run', 'guard', '--input', str(RUNS_DIR / ids[0]), '--keep-sdk']
                if opts.get('provider'):
                    gargv += ['--provider', opts['provider']]
                start = job.log.stat().st_size
                gcode = job.exec(gargv)
                gids = job.new_run_ids(start)
                job.run_ids += gids
                step['guard_run'] = gids[0] if gids else None
                out = _read_json(RUNS_DIR / gids[0] / 'output.json') if gids else None
                step['guard'] = (out or {}).get('verdict') or ('ok' if gcode == 0 else 'failed')
                if job.stop_requested:
                    return False
        return True

    def final_report(job: Job) -> None:
        """One report for the whole flow, from every step that ran (even if the flow stopped early)."""
        steps = {st['agent']: RUNS_DIR / st['run'] for st in job.steps if st.get('run') and (RUNS_DIR / st['run']).is_dir()}
        guards = {st['agent']: RUNS_DIR / st['guard_run'] for st in job.steps
                  if st.get('guard_run') and (RUNS_DIR / st['guard_run']).is_dir()}
        if not steps:
            return
        try:
            page = flow_report.build(p['name'], steps, guards)
        except Exception as e:  # a report bug must not hide the flow's result
            job.write(f'\n[ui] final report failed: {e}\n')
            return
        job.report = '/out/' + page.relative_to(OUT_DIR).as_posix()
        job.write(f'\n[ui] final report: {page}\n')

    def cleanup(job: Job) -> None:
        """Runs however the flow ends (done, failed, stopped, or the app quitting)."""
        policy = {'sdk': True, **(config.load().get('cleanup') or {})}
        if policy['sdk'] and p.get('flutter_version'):
            # only touches SDKs the harness installed
            job.exec(['clean', 'sdk', '--version', p['flutter_version']], even_if_stopped=True)
        if opts.get('delete_workspaces', True):
            for rid in job.run_ids:
                ws = RUNS_DIR / rid / 'workspace'
                if ws.is_dir():
                    shutil.rmtree(ws, ignore_errors=True)
            job.write('\n[ui] flow ended: run workspaces deleted (logs and reports stay)\n')

    def body(job: Job) -> bool:
        try:
            return steps_body(job)
        finally:
            final_report(job)
            cleanup(job)

    job = Job('pipeline', f'Whole flow on {p["name"]}', p['name'])
    job.steps = steps
    return start_job(job, body)

