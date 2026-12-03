"""Writes a readable report for every run into out/<project>/<run-id>/.

runs/<id>/ is the harness's raw log (prompt, command, stdout, workspace).
out/ is what people read: one self-contained report.html per run, the
structured output.json next to it, any screenshots the agent took, and an
out/index.html listing every report.

The renderer is generic: it walks the agent's output JSON, so a new agent
with a new schema gets a report without any code here.
"""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any, List

from harness.paths import OUT_DIR, RUNS_DIR


STYLE = """
:root{--bg:#f6f7f9;--panel:#fff;--ink:#18202b;--muted:#5b6676;--line:#d5dbe3;--wire:#2a6f97;--wire-soft:#e3eff6;
--ok:#2f7d4f;--ok-soft:#e4f3ea;--warn:#a46a00;--warn-soft:#fbf1dc;--bad:#b23a3a;--bad-soft:#f8e4e4;--code:#eef1f5;
--f-body:system-ui,-apple-system,"Segoe UI",sans-serif;--f-mono:ui-monospace,SFMono-Regular,Menlo,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#11161d;--panel:#18202a;--ink:#e6ebf1;--muted:#9aa6b5;--line:#2c3743;
--wire:#6fb3dc;--wire-soft:#1b2c3a;--ok:#6cc792;--ok-soft:#173326;--warn:#e6b450;--warn-soft:#3a2e12;--bad:#ec8080;
--bad-soft:#3d1d1d;--code:#1f2833;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 var(--f-body);padding:0 max(16px,env(safe-area-inset-left,0px)) 48px}
main{max-width:1100px;margin:0 auto}
header{padding:32px 0 16px;border-bottom:1px solid var(--line)}
.eyebrow{font:12px var(--f-mono);letter-spacing:.06em;text-transform:uppercase;color:var(--wire)}
h1{font-size:28px;margin:6px 0 8px} h2{font-size:20px;margin:36px 0 8px} h3{font-size:16px;margin:20px 0 6px}
.meta{display:flex;flex-wrap:wrap;gap:8px 20px;color:var(--muted);font-size:14px}
.meta b{color:var(--ink);font-variant-numeric:tabular-nums}
.task{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:16px 0;white-space:pre-wrap}
.summary{font-size:16px;max-width:780px}
code,pre{font-family:var(--f-mono);font-size:13px} code{background:var(--code);padding:1px 5px;border-radius:4px}
pre{background:var(--code);padding:12px;border-radius:8px;overflow-x:auto;white-space:pre-wrap}
.tbl{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--panel);margin:8px 0 16px}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);background:var(--bg);white-space:nowrap}
tr:last-child td{border-bottom:0}
td ul{margin:0;padding-left:16px}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:999px;white-space:nowrap;background:var(--wire-soft);color:var(--wire)}
.ok{background:var(--ok-soft);color:var(--ok)} .warn{background:var(--warn-soft);color:var(--warn)} .bad{background:var(--bad-soft);color:var(--bad)}
.qa{border-left:3px solid var(--wire);background:var(--panel);border-radius:0 8px 8px 0;padding:10px 14px;margin:10px 0}
.qa .who{font:12px var(--f-mono);color:var(--muted)}
.shots{display:flex;flex-wrap:wrap;gap:16px} .shots figure{margin:0;max-width:260px} .shots img{width:100%;border:1px solid var(--line);border-radius:12px}
.shots figcaption{font-size:13px;color:var(--muted)}
footer{margin-top:40px;padding-top:12px;border-top:1px solid var(--line);font-size:13px;color:var(--muted)}
a{color:var(--wire)}
"""

GOOD = {'ok', 'done', 'pass', 'passed', 'implemented', 'complete', 'accept', 'success', 'high_confidence', 'none'}
WARN = {'partial', 'todo', 'not run', 'pass_with_warnings', 'medium', 'accept_with_edits', 'unknown', 'not_run', 'flaky', 'stub', 'should'}
BAD = {'fail', 'failed', 'missing', 'high', 'error', 'rerun_agent', 'escalate_to_human', 'bug_in_code', 'must'}
ENUM_KEYS = {'status', 'verdict', 'severity', 'priority', 'implementation_status', 'kind', 'type', 'category',
             'level', 'recommended_action', 'confidence', 'result', 'platform', 'error_category'}


def esc(v: Any) -> str:
    return html.escape(str(v))


def title(key: str) -> str:
    return key.replace('_', ' ').capitalize()


def pill(value: str) -> str:
    v = str(value).lower()
    cls = 'ok' if v in GOOD else 'warn' if v in WARN else 'bad' if v in BAD else ''
    return f'<span class="pill {cls}">{esc(value)}</span>'


def cell(key: str, v: Any) -> str:
    if v is None:
        return '<span style="color:var(--muted)">–</span>'
    if isinstance(v, bool):
        return pill('yes' if v else 'no')
    if key in ENUM_KEYS and isinstance(v, str):
        return pill(v)
    if isinstance(v, list):
        if not v:
            return '<span style="color:var(--muted)">–</span>'
        if all(not isinstance(x, (dict, list)) for x in v):
            return '<ul>' + ''.join(f'<li>{fmt_text(x)}</li>' for x in v) + '</ul>'
        return render_list(key, v)
    if isinstance(v, dict):
        return render_dict(v)
    return fmt_text(v)


def fmt_text(v: Any) -> str:
    s = esc(v)
    # path:line citations read better as code
    if '/' in s and ' ' not in s and len(s) < 160:
        return f'<code>{s}</code>'
    return s.replace('\n', '<br>')


def render_dict(d: dict) -> str:
    rows = ''.join(f'<tr><th>{esc(title(k))}</th><td>{cell(k, v)}</td></tr>' for k, v in d.items())
    return f'<div class="tbl"><table>{rows}</table></div>'


def render_list(key: str, items: List[Any]) -> str:
    if not items:
        return '<p style="color:var(--muted)">(none)</p>'
    if not all(isinstance(x, dict) for x in items):
        return '<ul>' + ''.join(f'<li>{cell(key, x)}</li>' for x in items) + '</ul>'
    cols: List[str] = []
    for it in items:
        for k in it:
            if k not in cols:
                cols.append(k)
    head = ''.join(f'<th>{esc(title(c))}</th>' for c in cols)
    body = ''.join('<tr>' + ''.join(f'<td>{cell(c, it.get(c))}</td>' for c in cols) + '</tr>' for it in items)
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def render_output(out: dict, shots_html: str) -> str:
    parts = []
    for key, value in out.items():
        if key == 'summary':
            continue
        count = f' <span class="pill">{len(value)}</span>' if isinstance(value, list) else ''
        parts.append(f'<h2>{esc(title(key))}{count}</h2>')
        if key == 'build' and shots_html:
            parts.append(shots_html)
        if isinstance(value, list):
            parts.append(render_list(key, value))
        elif isinstance(value, dict):
            parts.append(render_dict(value))
        else:
            parts.append(f'<p>{cell(key, value)}</p>')
    return '\n'.join(parts)


def _project_name(meta: dict) -> str:
    return Path(meta.get('target') or 'unknown').name or 'unknown'


def build(run_dir: Path) -> Path:
    run_dir = Path(run_dir).resolve()
    meta = json.loads((run_dir / 'meta.json').read_text())
    out_file = run_dir / 'output.json'
    output = json.loads(out_file.read_text()) if out_file.exists() else None
    questions = []
    if (run_dir / 'questions.jsonl').exists():
        questions = [json.loads(l) for l in (run_dir / 'questions.jsonl').read_text().splitlines() if l.strip()]

    dest = OUT_DIR / _project_name(meta) / run_dir.name
    dest.mkdir(parents=True, exist_ok=True)
    if output is not None:
        (dest / 'output.json').write_text(json.dumps(output, indent=2, ensure_ascii=False))

    # Screenshots the agent saved in its workspace (never from the original source).
    shots_html = ''
    ws = Path(meta.get('workspace') or '')
    shots_dir = ws / 'build' / 'harness' / 'screens'
    if meta.get('workspace') and Path(meta['workspace']).resolve() != Path(meta.get('target', '')).resolve() \
            and shots_dir.is_dir():
        figs = []
        for img in sorted(shots_dir.glob('*.png')):
            (dest / 'screens').mkdir(exist_ok=True)
            shutil.copy2(img, dest / 'screens' / img.name)
            figs.append(f'<figure><img src="screens/{esc(img.name)}" alt="Screenshot {esc(img.name)}">'
                        f'<figcaption>{esc(img.name)}</figcaption></figure>')
        if figs:
            shots_html = '<div class="shots">' + ''.join(figs) + '</div>'

    ok = meta.get('ok')
    status = pill('ok') if ok else pill('failed') if ok is False else pill('not run')
    cost = meta.get('cost_usd')
    facts = [
        ('Project', _project_name(meta)), ('AI agent', meta.get('provider', 'claude-code')),
        ('Model', meta.get('model')),
        ('Skills', ', '.join(meta.get('skills') or [])),
        ('Turns', meta.get('turns')), ('Duration', f"{meta.get('duration_sec')} s" if meta.get('duration_sec') else None),
        ('Cost (API estimate)', f'${cost:.2f}' if isinstance(cost, (int, float)) else None),
        ('Questions asked', len(questions) if questions else None),
    ]
    facts_html = ''.join(f'<span>{esc(k)}: <b>{esc(v)}</b></span>' for k, v in facts if v not in (None, ''))

    body = [f'<header><div class="eyebrow">{esc(meta.get("agent"))} · {esc(run_dir.name)}</div>',
            f'<h1>{esc(meta.get("agent"))} report {status}</h1><div class="meta">{facts_html}</div></header>',
            f'<h2>Task</h2><div class="task">{esc(meta.get("task", ""))}</div>']
    if meta.get('error'):
        body.append(f'<h2>Error</h2><pre>{esc(meta["error"])}</pre>')
    caps = meta.get('capabilities') or {}
    weak = [k for k, v in caps.items() if not v]
    if weak or meta.get('provider_verified') is False or meta.get('unexpected_changes'):
        from harness.providers.base import CAPABILITIES
        items = [f'<li><b>{esc(k)}</b>: {esc(CAPABILITIES[k].split("(else: ")[-1].rstrip(")"))}</li>'
                 for k in weak if k in CAPABILITIES]
        if meta.get('provider_verified') is False:
            items.insert(0, f'<li>The <code>{esc(meta.get("provider"))}</code> config is <b>unverified</b>: '
                            'check this report closely.</li>')
        if meta.get('unexpected_changes'):
            items.insert(0, '<li><span class="pill bad">read-only agent changed files</span> '
                            + esc(', '.join(meta['unexpected_changes'][:10])) + '</li>')
        body.append('<h2>Guarantees in this run</h2><p>What this AI agent could not enforce itself, '
                    'and how the harness covered it:</p><ul>' + ''.join(items) + '</ul>')
    if output is not None:
        if output.get('summary'):
            body.append(f'<h2>Summary</h2><p class="summary">{esc(output["summary"])}</p>')
        body.append(render_output(output, shots_html))
    if questions:
        body.append(f'<h2>Questions to other agents <span class="pill">{len(questions)}</span></h2>')
        for q in questions:
            a = q.get('answer') or {}
            body.append(
                f'<div class="qa"><div class="who">{esc(q.get("from"))} → {esc(q.get("to"))} · '
                f'{esc(q.get("peer_run"))} · {esc(q.get("turns"))} turns · {esc(q.get("duration_sec"))} s · '
                f'${float(q.get("cost_usd") or 0):.2f}</div><p><b>Q:</b> {esc(q.get("question"))}</p>'
                f'<p><b>A:</b> {esc(a.get("answer", q.get("error", "")))}</p>'
                + (f'<p>{cell("evidence", a.get("evidence"))}</p>' if a.get('evidence') else '') + '</div>')
    denials = meta.get('permission_denials') or []
    if denials:
        rows = [{'tool': d.get('tool_name'), 'input': json.dumps(d.get('tool_input'), ensure_ascii=False)[:300]}
                for d in denials]
        body.append(f'<h2>Tool calls refused by the harness <span class="pill warn">{len(denials)}</span></h2>')
        body.append(render_list('denials', rows))
    body.append(f'<footer>Raw log: <code>{esc(run_dir)}</code> · Workspace: <code>{esc(meta.get("workspace"))}</code>'
                f' · <a href="../../index.html">All reports</a></footer>')

    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{esc(meta.get("agent"))} · {esc(run_dir.name)}</title><style>{STYLE}</style></head>'
            f'<body><main>{"".join(body)}</main></body></html>')
    (dest / 'report.html').write_text(page)
    build_index()
    return dest / 'report.html'


def build_index() -> Path:
    rows = []
    for rep in sorted(OUT_DIR.glob('*/*/report.html'), reverse=True):
        run_id, project = rep.parent.name, rep.parent.parent.name
        meta_file = RUNS_DIR / run_id / 'meta.json'
        meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        if run_id.startswith('flow-'):   # a whole flow's final report (flow_report.py)
            meta = {'agent': 'final flow report', 'ok': True, 'task': 'Technology, requirements, WBS, unit and integration tests'}
        ok = meta.get('ok')
        rows.append({'run': f'<a href="{esc(project)}/{esc(run_id)}/report.html">{esc(run_id)}</a>',
                     'project': esc(project), 'agent': esc(meta.get('agent', '')),
                     'status': pill('ok') if ok else pill('failed'),
                     'task': esc((meta.get('task') or '')[:140])})
    head = ''.join(f'<th>{c}</th>' for c in ('Run', 'Project', 'Agent', 'Status', 'Task'))
    body = ''.join('<tr>' + ''.join(f'<td>{r[c]}</td>' for c in ('run', 'project', 'agent', 'status', 'task'))
                   + '</tr>' for r in rows)
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>Agent reports</title>'
            f'<style>{STYLE}</style></head><body><main><header><div class="eyebrow">mobile-agent-harness · out/</div>'
            f'<h1>Agent reports</h1><div class="meta"><span>Reports: <b>{len(rows)}</b></span></div></header>'
            f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            f'</main></body></html>')
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / 'index.html').write_text(page)
    return OUT_DIR / 'index.html'


def cmd_report(args) -> int:
    runs = sorted(RUNS_DIR.iterdir()) if args.all else [Path(r) for r in args.runs]
    for r in runs:
        meta = Path(r) / 'meta.json'
        # the guard's verdict is shown in the flow report, not on a page of its own
        if meta.exists() and json.loads(meta.read_text()).get('agent') != '05-output-guard':
            print(build(Path(r)))
    return 0
