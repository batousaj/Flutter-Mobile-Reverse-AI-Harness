import { useMemo, useState } from 'react';
import { useResizable } from '../../hooks/useResizable';
import { api } from '../../api/client';
import { useHarness } from '../../app/HarnessContext';
import { ReportDownloads, stepReport } from '../reports/ReportViewer';
import { LogView } from '../../components/LogView';
import { StatusPill } from '../../components/Pill';
import { useRunDetail } from '../../hooks/useRunDetail';
import { num, short } from '../../lib/agents';
import { duration, money } from '../../lib/format';
import { QAItem } from '../questions/QAItem';
import { stepViews } from './flowModel';

type Tab = 'log' | 'questions' | 'output';

/** Right-hand panel: configure, run, stop, ask and inspect the selected step. */
export function StepPanel() {
  const width = useResizable('panelWidth', 360, 280, 720, 'left');
  const { state, runs, project, step, form, updateForm, act, notify, openReport } = useHarness();
  const [tab, setTab] = useState<Tab>('log');
  const views = useMemo(() => stepViews(state, runs, project), [state, runs, project]);
  const view = views[step];
  const detail = useRunDetail(tab === 'log' ? null : view?.run);
  const agent = state?.agents.find((a) => a.id === step);
  if (!state || !project || !agent || !view) return null;

  const f = form(step);
  const set = (patch: Partial<typeof f>) => updateForm(step, patch);
  const r = view.run;
  const src = state.flow_input[step];
  const srcRun = src ? runs.find((x) => x.agent === src && x.status === 'ok') : undefined;
  const inputRuns = runs.filter((x) => x.status === 'ok' && x.agent !== step);
  const askable = runs.find((x) => x.agent === step && x.askable);
  const running = view.status === 'running';

  const run = () =>
    act(
      () =>
        api.runStep({
          project: project.name, agent: step, task: f.task, input: f.input, model: f.model || null, budget: f.budget || null,
          provider: f.provider || null, keep_workspace: f.keepWorkspace, skip_setup: f.skipSetup,
        }),
      `${short(step)} started`,
    );
  const ask = () => {
    if (!f.question.trim()) return notify('Type a question first');
    act(() => api.ask(step, f.question, askable!.id, project.name), 'Question sent').then((j) => {
      if (j) {
        set({ question: '' });
        setTab('log');
      }
    });
  };

  return (
    <div className="insp-wrap">
      {/* on the left edge, outside the scrolling panel so it stays full height */}
      <div className="side-resize left" title="Drag to resize · double-click to reset" {...width.handle} />
      <aside className="insp" style={{ width: width.value }} {...width.attrs}>
        <div>
          <div className="label flush">Step {num(step)}</div>
          <h2>{agent.name}</h2>
          <div className="muted small">{agent.description}</div>
        </div>

        {r && (
          <div className="box">
            <div className="row-inline">
              <StatusPill status={r.status} />
              <span className="mono">
                {money(r.cost_usd)} · {r.turns ?? '–'} turns · {duration(r.duration_sec)}
              </span>
              <span className="sp" />
              {r.report && <button className="btn sm primary" onClick={() => openReport(stepReport(r))}>View report</button>}
                    {r.report && <ReportDownloads base={r.report.replace(/\/report\.html$/, '')} name={r.id} />}
            </div>
            <div className="mono muted tiny">{r.id} · workspace {r.workspace}</div>
            {r.error && <div className="error small">{r.error}</div>}
            {r.headline && <div className="small">{r.headline}</div>}
          </div>
        )}

        <div className="field">
          <label>Task</label>
          <textarea className="input" value={f.task} onChange={(e) => set({ task: e.target.value })} />
        </div>
        <div className="field">
          <label>Input</label>
          <select className="input" value={f.input} onChange={(e) => set({ input: e.target.value })}>
            {src && <option value="auto">Latest {short(src)} run {srcRun ? `(${srcRun.id.slice(0, 15)})` : '(none yet)'}</option>}
            <option value="">None</option>
            {inputRuns.map((x) => (
              <option key={x.id} value={x.id}>{x.id}</option>
            ))}
          </select>
        </div>
        <div className="row">
          <div className="field">
            <label>Model</label>
            <select className="input" value={f.model} onChange={(e) => set({ model: e.target.value })}>
              {['', 'sonnet', 'haiku', 'opus'].map((m) => (
                <option key={m} value={m}>{m || `${agent.model} (agent default)`}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Budget (USD)</label>
            <input className="input mono" placeholder={String(agent.max_budget_usd)} value={f.budget} onChange={(e) => set({ budget: e.target.value })} />
          </div>
        </div>
        <div className="field">
          <label>AI agent</label>
          <select className="input" value={f.provider} onChange={(e) => set({ provider: e.target.value })}>
            <option value="">default</option>
            {state.providers.map((p) => (
              <option key={p.name}>{p.name}</option>
            ))}
          </select>
        </div>
        <label className="check">
          <input type="checkbox" checked={f.keepWorkspace} onChange={(e) => set({ keepWorkspace: e.target.checked })} /> Keep workspace (so others can ask this agent)
        </label>
        <label className="check">
          <input type="checkbox" checked={f.skipSetup} onChange={(e) => set({ skipSetup: e.target.checked })} /> Skip setup commands (flutter pub get…)
        </label>

        <div className="row-inline">
          {running && view.job ? (
            <button className="btn danger" onClick={() => act(() => api.stop(view.job!.id), 'Stopping…')}>Stop</button>
          ) : (
            <button className="btn primary" onClick={run}>Run this step</button>
          )}
          {r?.status === 'ok' && (
            <button className="btn" onClick={() => act(() => api.runStep({ project: project.name, agent: '05-output-guard', input: r.id, provider: f.provider || null }), 'Guard started')}>
              Guard this run
            </button>
          )}
        </div>

        {askable && (
          <div className="box">
            <b className="small">Ask {short(step)}</b>
            <textarea className="input" placeholder="A question for this agent's last run" value={f.question} onChange={(e) => set({ question: e.target.value })} />
            <button className="btn sm" onClick={ask}>Ask (resumes its session)</button>
          </div>
        )}

        <div className="tabs">
          {(['log', 'questions', 'output'] as Tab[]).map((t) => (
            <button key={t} className={tab === t ? 'on' : ''} onClick={() => setTab(t)}>
              {t[0].toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>
        {tab === 'log' && <LogView jobId={view.job?.id} />}
        {tab !== 'log' && !r && <div className="muted">Not run yet.</div>}
        {tab !== 'log' && r && !detail && <div className="muted">Loading…</div>}
        {tab === 'questions' && detail && (
          detail.questions.length + detail.answers.length ? (
            <div>
              {detail.questions.map((q, i) => <QAItem key={`q${i}`} qa={q} direction="asked" />)}
              {detail.answers.map((q, i) => <QAItem key={`a${i}`} qa={q} direction="answered" />)}
            </div>
          ) : (
            <div className="muted">No questions asked or answered.</div>
          )
        )}
        {tab === 'output' && detail && <pre className="log">{JSON.stringify(detail.output, null, 2) ?? '(no output)'}</pre>}
      </aside>
    </div>
  );
}
