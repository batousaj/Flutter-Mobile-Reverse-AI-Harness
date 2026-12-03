"""The final report of a whole flow: one page plus spreadsheet files, in out/<project>/flow-<stamp>/.

Per-step reports (html_report.py) show one agent's raw output. This one reads the
latest output of every step and answers the questions people ask after a flow:
what is the app built with, what must be built (requirements + WBS), and which
tests pass or fail (unit and integration). Each 05 Output Guard verdict appears
next to the step it checked.

Files written:
  report.html          the page (self-contained, opens offline)
  summary.json         what the desktop app lists
  flow.json            every step's output, combined
  technology.csv       packages with version, category and purpose
  requirements.csv     requirements with acceptance criteria and status
  wbs.csv              work breakdown structure
  unit-tests.csv       unit test failures and the tests written
  integration-tests.csv  integration test results per file
  screens/             simulator screenshots, when 06 took any
"""

from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from harness.paths import OUT_DIR
from harness.reporting.html_report import STYLE, build_index, cell, esc, pill, render_list

FLUTTER, SCREENS, BA, UNIT, INTEGRATION = (
    '01-flutter', '06-screen-inventory', '04-ba-analyst', '02-unit-test', '03-integration-test')
STEP_NAMES = {FLUTTER: '01 Flutter', SCREENS: '06 Screens & features', BA: '04 Business analysis',
              UNIT: '02 Unit tests', INTEGRATION: '03 Integration tests'}

EXTRA_STYLE = """
.tiles{display:flex;flex-wrap:wrap;gap:12px;margin:10px 0 16px}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 16px;min-width:120px}
.tile b{display:block;font-size:24px;font-variant-numeric:tabular-nums}
.tile span{font-size:12.5px;color:var(--muted)}
.tile.ok b{color:var(--ok)} .tile.bad b{color:var(--bad)} .tile.warn b{color:var(--warn)}
.tile.ok,.tile.bad,.tile.warn{background:var(--panel)}
nav.toc{display:flex;flex-wrap:wrap;gap:6px 14px;margin:14px 0 0;font-size:14px}
.files a{display:inline-block;margin:0 12px 6px 0}
td.indent-1{padding-left:28px} td.indent-2{padding-left:48px} td.indent-3{padding-left:68px}
.missing{color:var(--muted);font-style:italic}
"""


def _read(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _write_csv(path: Path, header: List[str], rows: Iterable[List[Any]]) -> None:
    # utf-8-sig so Excel opens Vietnamese text correctly
    with path.open('w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            w.writerow(['; '.join(map(str, v)) if isinstance(v, list) else ('' if v is None else v) for v in r])


def _table(header: List[str], rows: List[List[str]]) -> str:
    if not rows:
        return '<p class="missing">(none)</p>'
    head = ''.join(f'<th>{esc(h)}</th>' for h in header)
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _tiles(items: List[tuple]) -> str:
    return '<div class="tiles">' + ''.join(
        f'<div class="tile {cls}"><b>{esc(v)}</b><span>{esc(label)}</span></div>' for label, v, cls in items) + '</div>'


def _missing(agent: str) -> str:
    return f'<p class="missing">{esc(STEP_NAMES[agent])} has no result in this flow.</p>'


def build(project: str, steps: Dict[str, Path], guards: Dict[str, Path]) -> Path:
    """steps: agent id -> its run folder; guards: agent id -> the guard run that checked it."""
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    dest = OUT_DIR / project / f'flow-{stamp}'
    dest.mkdir(parents=True, exist_ok=True)

    metas = {a: _read(d / 'meta.json') or {} for a, d in steps.items()}
    outs = {a: _read(d / 'output.json') for a, d in steps.items()}
    verdicts = {a: _read(d / 'output.json') for a, d in guards.items()}
    out = lambda a: outs.get(a) or {}   # noqa: E731

    # ---------- steps ----------
    step_rows, summary_steps, total_cost = [], [], 0.0
    for agent in (FLUTTER, SCREENS, BA, UNIT, INTEGRATION):
        meta, v = metas.get(agent), verdicts.get(agent) or {}
        status = 'not run' if not meta else ('ok' if meta.get('ok') else 'failed')
        cost = (meta or {}).get('cost_usd') or 0
        total_cost += cost
        guard_cost = (_read(guards[agent] / 'meta.json') or {}).get('cost_usd') or 0 if agent in guards else 0
        total_cost += guard_cost
        step_rows.append([esc(STEP_NAMES[agent]), pill(status), pill(v['verdict']) if v.get('verdict') else '–',
                          esc(v.get('summary', '')) if v else '', f'${cost + guard_cost:.2f}',
                          f'<code>{esc(steps[agent].name)}</code>' if agent in steps else '–'])
        summary_steps.append({'agent': agent, 'status': status, 'verdict': v.get('verdict'),
                              'run': steps[agent].name if agent in steps else None})

    # ---------- technology ----------
    app = out(SCREENS).get('app') or {}
    tech = out(SCREENS).get('tech_stack') or {}
    packages = tech.get('packages') or []
    _write_csv(dest / 'technology.csv', ['Package', 'Version', 'Category', 'Purpose'],
               ([p.get('name'), p.get('version'), p.get('category'), p.get('purpose')] for p in packages))
    tech_facts = [('Flutter', tech.get('flutter_version')), ('Dart SDK', tech.get('dart_sdk')),
                  ('Platforms', ', '.join(tech.get('platforms') or [])), ('Architecture', tech.get('architecture')),
                  ('Routing', app.get('router')), ('State management', app.get('state_management')),
                  ('Flavors', ', '.join(app.get('flavors') or [])),
                  ('Backend services', ', '.join(tech.get('backend_services') or []))]
    tech_html = (render_list('facts', [{'item': k, 'value': v} for k, v in tech_facts if v])
                 if outs.get(SCREENS) else _missing(SCREENS))
    if packages:
        tech_html += f'<h3>Packages <span class="pill">{len(packages)}</span></h3>' + _table(
            ['Package', 'Version', 'Category', 'Purpose'],
            [[f'<code>{esc(p.get("name"))}</code>', esc(p.get('version')), pill(p.get('category', '')),
              esc(p.get('purpose'))] for p in packages])

    # ---------- features ----------
    features = out(SCREENS).get('features') or []
    screens = out(SCREENS).get('screens') or []
    feat_html = _tiles([('screens', len(screens), ''), ('features', len(features), ''),
                        ('complete', sum(f.get('status') == 'complete' for f in features), 'ok'),
                        ('partial / stub', sum(f.get('status') in ('partial', 'stub') for f in features), 'warn')]) \
        + _table(['Id', 'Feature', 'Status', 'Screens', 'Description'],
                 [[esc(f.get('id')), esc(f.get('name')), pill(f.get('status', '')), esc(len(f.get('screen_ids') or [])),
                   esc(f.get('description'))] for f in features]) if outs.get(SCREENS) else _missing(SCREENS)

    # ---------- requirements + WBS ----------
    reqs = out(BA).get('requirements') or []
    _write_csv(dest / 'requirements.csv',
               ['Id', 'Requirement', 'Type', 'Priority', 'Status', 'Acceptance criteria', 'Test scenarios', 'Evidence'],
               ([r.get('id'), r.get('statement'), r.get('type'), r.get('priority'), r.get('implementation_status'),
                 [f"Given {c.get('given')} When {c.get('when')} Then {c.get('then')}" for c in r.get('acceptance_criteria') or []],
                 [f"{t.get('level')}: {t.get('name')}" for t in r.get('test_scenarios') or []], r.get('evidence') or []]
                for r in reqs))
    wbs = out(BA).get('wbs') or []
    depth = {}
    for w in wbs:
        depth[w.get('id')] = depth.get(w.get('parent_id'), -1) + 1 if w.get('parent_id') else 0
    _write_csv(dest / 'wbs.csv', ['WBS id', 'Parent', 'Work package', 'Deliverable', 'Requirements', 'Status', 'Effort (days)'],
               ([w.get('id'), w.get('parent_id'), w.get('name'), w.get('deliverable'), w.get('requirement_ids') or [],
                 w.get('status'), w.get('effort_days')] for w in wbs))
    effort = sum(w.get('effort_days') or 0 for w in wbs)
    req_html = (_tiles([('requirements', len(reqs), ''),
                        ('implemented', sum(r.get('implementation_status') == 'implemented' for r in reqs), 'ok'),
                        ('partial', sum(r.get('implementation_status') == 'partial' for r in reqs), 'warn'),
                        ('missing', sum(r.get('implementation_status') == 'missing' for r in reqs), 'bad')])
                + _table(['Id', 'Requirement', 'Priority', 'Status', 'Criteria', 'Tests'],
                         [[esc(r.get('id')), esc(r.get('statement')), pill(r.get('priority', '')),
                           pill(r.get('implementation_status', '')), esc(len(r.get('acceptance_criteria') or [])),
                           cell('tests', [f"{t.get('level')}: {t.get('name')}" for t in r.get('test_scenarios') or []])]
                          for r in reqs])) if outs.get(BA) else _missing(BA)
    wbs_html = (_tiles([('work packages', len(wbs), ''), ('remaining effort (days)', f'{effort:g}', ''),
                        ('done', sum(w.get('status') == 'done' for w in wbs), 'ok'),
                        ('todo', sum(w.get('status') == 'todo' for w in wbs), 'warn')])
                + _table(['WBS', 'Work package', 'Deliverable', 'Requirements', 'Status', 'Days'],
                         [[esc(w.get('id')), f'<span class="indent-{min(depth.get(w.get("id"), 0), 3)}">'
                           + ('&nbsp;' * 4 * min(depth.get(w.get('id'), 0), 3)) + f'{esc(w.get("name"))}</span>',
                           esc(w.get('deliverable')), esc(', '.join(w.get('requirement_ids') or [])),
                           pill(w.get('status', '')), esc(w.get('effort_days') if w.get('effort_days') is not None else '–')]
                          for w in wbs])) if outs.get(BA) else _missing(BA)

    # ---------- unit tests ----------
    unit = out(UNIT)
    totals = unit.get('totals') or {}
    failures = unit.get('failures') or []
    written = unit.get('tests_written') or []
    _write_csv(dest / 'unit-tests.csv', ['Kind', 'Test', 'File', 'Result', 'Category', 'Root cause', 'Suggested fix'],
               [['failure', f.get('test'), f.get('file'), 'failed', f.get('category'), f.get('root_cause'),
                 f.get('suggested_fix')] for f in failures]
               + [['written', t.get('covers'), t.get('file'), 'passed' if t.get('passes') else 'failed', '', '', '']
                  for t in written])
    unit_html = (_tiles([('tests run', totals.get('run', 0), ''), ('passed', totals.get('passed', 0), 'ok'),
                         ('failed', totals.get('failed', 0), 'bad' if totals.get('failed') else 'ok'),
                         ('skipped', totals.get('skipped', 0), 'warn' if totals.get('skipped') else '')])
                 + (f'<p class="summary">{esc(unit.get("summary"))}</p>' if unit.get('summary') else '')
                 + f'<h3>Failures <span class="pill {"bad" if failures else "ok"}">{len(failures)}</span></h3>'
                 + _table(['Test', 'File', 'Category', 'Root cause', 'Suggested fix'],
                          [[esc(f.get('test')), f'<code>{esc(f.get("file"))}</code>', pill(f.get('category', '')),
                            esc(f.get('root_cause')), esc(f.get('suggested_fix'))] for f in failures])
                 + (f'<h3>Tests written <span class="pill">{len(written)}</span></h3>' + _table(
                     ['File', 'Covers', 'Passes'],
                     [[f'<code>{esc(t.get("file"))}</code>', esc(t.get('covers')), pill('passed' if t.get('passes') else 'failed')]
                      for t in written]) if written else '')
                 + (f'<h3>Coverage gaps</h3>{cell("gaps", unit.get("coverage_gaps"))}' if unit.get('coverage_gaps') else '')
                 ) if outs.get(UNIT) else _missing(UNIT)

    # ---------- integration tests ----------
    integ = out(INTEGRATION)
    results = integ.get('results') or []
    _write_csv(dest / 'integration-tests.csv', ['File', 'Status', 'Duration (s)', 'Failure category', 'Root cause', 'Command'],
               ([r.get('file'), r.get('status'), r.get('duration_sec'), r.get('failure_category'), r.get('root_cause'),
                 r.get('command')] for r in results))
    device = integ.get('device') or {}
    count = lambda s: sum(r.get('status') == s for r in results)   # noqa: E731
    integ_html = (_tiles([('test files', len(results), ''), ('passed', count('passed'), 'ok'),
                          ('failed', count('failed'), 'bad' if count('failed') else 'ok'),
                          ('not run', count('not_run'), 'warn' if count('not_run') else '')])
                  + (f'<p>Device: <b>{esc(device.get("name"))}</b> ({esc(device.get("kind"))})</p>' if device else '')
                  + (f'<p class="summary">{esc(integ.get("summary"))}</p>' if integ.get('summary') else '')
                  + _table(['File', 'Status', 'Seconds', 'Failure', 'Root cause'],
                           [[f'<code>{esc(r.get("file"))}</code>', pill(r.get('status', '')), esc(r.get('duration_sec')),
                             pill(r.get('failure_category', '')), esc(r.get('root_cause'))] for r in results])
                  + (f'<h3>Excluded</h3>' + render_list('excluded', integ.get('excluded')) if integ.get('excluded') else '')
                  ) if outs.get(INTEGRATION) else _missing(INTEGRATION)

    # ---------- build + screenshots ----------
    build_info = out(SCREENS).get('build') or {}
    shots_html = ''
    if SCREENS in steps:
        src = OUT_DIR / project / steps[SCREENS].name / 'screens'
        if src.is_dir():
            shutil.copytree(src, dest / 'screens', dirs_exist_ok=True)
            shots_html = '<div class="shots">' + ''.join(
                f'<figure><img src="screens/{esc(p.name)}" alt="{esc(p.name)}"><figcaption>{esc(p.name)}</figcaption></figure>'
                for p in sorted((dest / 'screens').glob('*.png'))) + '</div>'
    build_html = (render_list('build', [{k: build_info.get(k) for k in ('platform', 'device', 'status', 'error_category', 'error', 'launched')}])
                  + shots_html) if build_info else '<p class="missing">No build information.</p>'

    # ---------- risks and open questions ----------
    issues = ([{'from': '04 BA', 'kind': 'risk', 'text': r} for r in out(BA).get('risks') or []]
              + [{'from': '04 BA', 'kind': 'ambiguity', 'text': f"{a.get('question')} — {a.get('why_it_matters')}"}
                 for a in out(BA).get('ambiguities') or []]
              + [{'from': STEP_NAMES[a][:2], 'kind': 'open question', 'text': q}
                 for a in (FLUTTER, SCREENS) for q in out(a).get('open_questions') or []]
              + [{'from': '05 Guard', 'kind': f'unsupported claim ({STEP_NAMES[a][:2]})', 'text': c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)}
                 for a, v in verdicts.items() for c in (v or {}).get('unsupported_claims') or []])

    files = ['technology.csv', 'requirements.csv', 'wbs.csv', 'unit-tests.csv', 'integration-tests.csv', 'flow.json']
    done = sum(s['status'] == 'ok' for s in summary_steps)
    sections = [('steps', 'Steps and guard verdicts', _table(['Step', 'Status', 'Guard', 'Guard summary', 'Cost', 'Run'], step_rows)),
                ('technology', 'Technology', tech_html),
                ('features', 'Features and screens', feat_html),
                ('requirements', 'Requirements', req_html),
                ('wbs', 'Work breakdown structure (WBS)', wbs_html),
                ('unit', 'Unit tests', unit_html),
                ('integration', 'Integration tests', integ_html),
                ('build', 'Simulator build', build_html),
                ('issues', 'Risks and open questions', render_list('issues', issues))]
    body = [f'<header><div class="eyebrow">Final report · {esc(project)} · flow-{esc(stamp)}</div>',
            f'<h1>{esc(project)}: flow report</h1><div class="meta">'
            f'<span>Steps done: <b>{done} / 5</b></span><span>Cost (API estimate): <b>${total_cost:.2f}</b></span>'
            f'<span>Date: <b>{datetime.now():%Y-%m-%d %H:%M}</b></span></div>',
            '<nav class="toc">' + ''.join(f'<a href="#{k}">{esc(t)}</a>' for k, t, _ in sections) + '</nav></header>',
            '<h2>Files</h2><p class="files">' + ''.join(f'<a href="{f}" download>{f}</a>' for f in files) + '</p>']
    body += [f'<h2 id="{k}">{esc(t)}</h2>{h}' for k, t, h in sections]
    body.append('<footer>Generated by mobile-agent-harness from each step\'s output.json. '
                'CSV files open in Excel or Google Sheets.</footer>')
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{esc(project)} flow report</title><style>{STYLE}{EXTRA_STYLE}</style></head>'
            f'<body><main>{"".join(body)}</main></body></html>')
    (dest / 'report.html').write_text(page)

    (dest / 'flow.json').write_text(json.dumps(
        {'project': project, 'created': stamp,
         'steps': {a: {'run': steps[a].name, 'output': outs.get(a), 'guard': verdicts.get(a)} for a in steps}},
        indent=2, ensure_ascii=False))
    (dest / 'summary.json').write_text(json.dumps(
        {'id': f'flow-{stamp}', 'project': project, 'created': stamp, 'steps_done': done, 'cost_usd': round(total_cost, 4),
         'steps': summary_steps, 'files': files,
         'unit': {k: totals.get(k) for k in ('run', 'passed', 'failed', 'skipped')} if outs.get(UNIT) else None,
         'integration': {'passed': count('passed'), 'failed': count('failed'), 'not_run': count('not_run')} if outs.get(INTEGRATION) else None,
         'requirements': len(reqs), 'wbs_items': len(wbs)}, indent=2))
    build_index()
    return dest / 'report.html'
