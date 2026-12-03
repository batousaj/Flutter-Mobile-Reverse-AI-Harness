"""Local HTTP server for the desktop app: serves ui/dist and the JSON API.

Every button in the UI starts a job, and a job only ever runs `run.py <command>`
as a subprocess, so the app does exactly what the CLI does: same isolation, same
permissions, same logs. The server binds to 127.0.0.1, checks the Host header and
requires a per-launch token on /api, so other web pages can't drive it.
"""

from __future__ import annotations

import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import signal
import threading
import time
from pathlib import Path
from typing import Optional
import mimetypes
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from harness.paths import OUT_DIR, UI_DIR
from harness.ui import data
from harness.ui.actions import action
from harness.ui.jobs import JOBS, WIN

# A fixed token can be set for `npm run dev` (see ui/README.md); otherwise a new one per launch.
TOKEN = os.environ.get('HARNESS_UI_TOKEN') or secrets.token_urlsafe(18)
DIST = UI_DIR / 'dist'


class Handler(BaseHTTPRequestHandler):
    server_version = 'AgentHarnessUI'

    def log_message(self, *_):  # quiet
        pass

    def _host_ok(self) -> bool:
        host = (self.headers.get('Host') or '').split(':')[0]
        return host in ('127.0.0.1', 'localhost')

    def _send(self, code: int, body: bytes, ctype: str, extra: Optional[dict] = None):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode(), 'application/json')

    def _file(self, base: Path, rel: str):
        f = (base / unquote(rel)).resolve()
        if base.resolve() not in f.parents or not f.is_file():
            return self._send(404, b'not found', 'text/plain')
        ctype = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
        self._send(200, f.read_bytes(), ctype)

    def _report_zip(self, rel: str):
        """A report folder (report.html, CSV files, output.json, screenshots) as a zip download."""
        folder = (OUT_DIR / unquote(rel)).resolve()
        if OUT_DIR.resolve() not in folder.parents or not (folder / 'report.html').is_file():
            return self._send(404, b'not found', 'text/plain')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(folder.rglob('*')):
                if f.is_file():
                    zf.write(f, f'{folder.name}/{f.relative_to(folder).as_posix()}')
        self.send_response(200)
        self.send_header('Content-Type', 'application/zip')
        self.send_header('Content-Disposition', f'attachment; filename="{folder.name}-report.zip"')
        self.send_header('Content-Length', str(buf.tell()))
        self.end_headers()
        self.wfile.write(buf.getvalue())

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b'forbidden', 'text/plain')
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ('/', '/index.html'):
            index = DIST / 'index.html'
            if not index.is_file():
                return self._send(500, b'The UI is not built: run `npm install && npm run build` in ui/', 'text/plain')
            page = index.read_text().replace('__HARNESS_TOKEN__', TOKEN)
            return self._send(200, page.encode(), 'text/html; charset=utf-8')
        if url.path.startswith('/out/') and url.path.endswith('/report.zip'):
            return self._report_zip(url.path[5:-len('/report.zip')])
        if url.path.startswith('/out/'):
            return self._file(OUT_DIR, url.path[5:])
        if not url.path.startswith('/api/'):
            return self._file(DIST, url.path.lstrip('/'))   # built assets (JS, CSS)
        if self.headers.get('X-Harness-Token') != TOKEN:
            return self._json(403, {'error': 'bad token'})
        try:
            if url.path == '/api/state':
                return self._json(200, data.state())
            if url.path == '/api/runs':
                return self._json(200, data.all_runs(q.get('project')))
            if url.path == '/api/reports':
                return self._json(200, data.flow_reports(q.get('project')))
            if url.path == '/api/run':
                return self._json(200, data.run_detail(q['id']))
            if url.path == '/api/sdk':
                return self._json(200, data.sdk_rows())
            if url.path == '/api/job':
                job = JOBS.get(q.get('id', ''))
                if not job:
                    return self._json(404, {'error': 'unknown job'})
                offset = int(q.get('offset', 0))
                with job.log.open('rb') as fh:
                    fh.seek(offset)
                    chunk = fh.read(200_000)
                return self._json(200, {**job.to_dict(), 'log': chunk.decode('utf-8', 'replace'),
                                        'offset': offset + len(chunk)})
            return self._json(404, {'error': 'unknown endpoint'})
        except (ValueError, KeyError) as e:
            return self._json(400, {'error': str(e)})

    def do_POST(self):
        if not self._host_ok() or self.headers.get('X-Harness-Token') != TOKEN:
            return self._json(403, {'error': 'forbidden'})
        try:
            n = int(self.headers.get('Content-Length') or 0)
            body = json.loads(self.rfile.read(n) or b'{}')
            return self._json(200, action(urlparse(self.path).path, body))
        except LookupError:
            return self._json(404, {'error': 'unknown endpoint'})
        except SystemExit as e:   # harness helpers exit with a message on bad input
            return self._json(400, {'error': str(e)})
        except (ValueError, KeyError, TypeError) as e:
            return self._json(400, {'error': str(e)})


def _open_window(url: str) -> bool:
    """A real window: pywebview if installed, else a Chrome/Edge app window, else the browser."""
    try:
        import webview  # type: ignore
        webview.create_window('Agent Harness', url, width=1380, height=880, min_size=(900, 600))
        webview.start()
        return True   # blocks until the window closes
    except ImportError:
        pass
    candidates = []
    if sys.platform == 'darwin':
        for app in ('Google Chrome', 'Microsoft Edge', 'Brave Browser'):
            if Path(f'/Applications/{app}.app').exists():
                candidates.append(['open', '-na', app, '--args', f'--app={url}', '--window-size=1380,880'])
    elif WIN:
        for exe in (r'%ProgramFiles%\Google\Chrome\Application\chrome.exe',
                    r'%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe'):
            path = os.path.expandvars(exe)
            if Path(path).exists():
                candidates.append([path, f'--app={url}', '--window-size=1380,880'])
    else:
        for exe in ('google-chrome', 'chromium', 'microsoft-edge'):
            if shutil.which(exe):
                candidates.append([exe, f'--app={url}'])
    for cmd in candidates:
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return False
        except OSError:
            continue
    webbrowser.open(url)
    return False


def cmd_ui(args) -> int:
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    url = f'http://127.0.0.1:{args.port}/'
    print(f'[ui] Agent Harness running at {url}  (Ctrl+C to quit; running jobs are stopped)')
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def quit_on_signal(signum, frame):
        raise KeyboardInterrupt
    # `kill` or closing the terminal also stops jobs and lets flows clean up, like Ctrl+C.
    for sig in (signal.SIGTERM, getattr(signal, 'SIGHUP', None)):
        if sig is not None:
            signal.signal(sig, quit_on_signal)
    try:
        if not args.no_open and _open_window(url):
            return 0      # pywebview window closed
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        running = [job for job in JOBS.values() if job.status == 'running']
        for job in running:
            job.stop()
        if running:
            print('[ui] stopping running jobs and cleaning up...')
        deadline = time.time() + 30     # Job.stop hard-kills after 15s; then flows delete their workspaces
        while time.time() < deadline and any(job.status == 'running' for job in running):
            time.sleep(0.3)
        server.shutdown()
    return 0

