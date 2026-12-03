import { useMemo, useState } from 'react';
import { api } from '../../api/client';
import { useHarness } from '../../app/HarnessContext';
import { Empty, ViewHead } from '../../components/Shell';
import { LogView } from '../../components/LogView';
import { Pill, StatusPill } from '../../components/Pill';
import { money } from '../../lib/format';
import { ASK_LINKS, flowJob, linkId, stepViews } from './flowModel';
import { FlowGraph } from './graph/FlowGraph';
import { FinalReport } from '../reports/FinalReport';
import { LinkPanel } from './LinkPanel';

export function PipelineView() {
  const { state, runs, project, step, setStep, act, form, flowOptions, setFlowOptions } = useHarness();
  const [pickedLink, setPickedLink] = useState<string | null>(null);
  const views = useMemo(() => stepViews(state, runs, project), [state, runs, project]);

  if (!state) return null;
  if (!project) {
    return (
      <>
        <ViewHead title="Pipeline" />
        <Empty>Add a Flutter project on the left (paste its folder path) to start.</Empty>
      </>
    );
  }

  const fj = flowJob(state, project);
  const flowRunning = fj?.status === 'running';
  const done = state.flow.filter((a) => views[a]?.status === 'ok').length;
  const cost = state.flow.reduce((n, a) => n + (views[a]?.run?.cost_usd ?? 0) + (views[a]?.guardRun?.cost_usd ?? 0), 0);
  const link = ASK_LINKS.find((l) => linkId(l) === pickedLink) ?? null;

  const runFlow = () => {
    const tasks: Record<string, string> = {};
    for (const a of state.flow) tasks[a] = form(a).task;
    act(
      () =>
        api.runFlow({
          project: project.name,
          tasks,
          guard: flowOptions.guard,
          delete_workspaces: flowOptions.deleteWorkspaces,
          provider: flowOptions.provider || null,
          model: flowOptions.model || null,
        }),
      'Flow started',
    );
  };

  return (
    <>
      <ViewHead
        title="Pipeline"
        note={
          <>
            {flowRunning && <Pill tone="run">flow running</Pill>} {done} of {state.flow.length} steps done · {money(cost)}
          </>
        }
      >
        {flowRunning && fj && (
          <button className="btn danger" onClick={() => act(() => api.stop(fj.id), 'Stopping…')}>
            Stop flow
          </button>
        )}
        {!project.profile && (
          <button className="btn" onClick={() => act(() => api.init(project.name), 'Profiling started (see Activity)')}>
            Profile project (init)
          </button>
        )}
        <button className="btn primary" disabled={flowRunning} onClick={runFlow}>
          Run whole flow
        </button>
      </ViewHead>

      <FlowGraph flow={state.flow} views={views} pickedStep={step} onPickStep={setStep} pickedLink={pickedLink} onPickLink={setPickedLink} />

      <div className="legend">
        <span><i className="sw sw-input" /> result passed on (--input)</span>
        <span><i className="sw sw-ask" /> question and answer (run.py ask) · click a line to read them</span>
        <span><i className="sw sw-guard" /> 05 Output Guard checks the step</span>
        <span><i className="sw sw-seq" /> runs after</span>
        <span className="muted">Drag cards to rearrange; use the controls to zoom.</span>
      </div>

      {link && <LinkPanel link={link} views={views} onClose={() => setPickedLink(null)} />}

      <div className="flowopts">
        <b>Whole flow options</b>
        <label className="check">
          <input type="checkbox" checked={flowOptions.guard} onChange={(e) => setFlowOptions({ guard: e.target.checked })} /> Guard after each step
        </label>
        <label className="check">
          <input type="checkbox" checked={flowOptions.deleteWorkspaces} onChange={(e) => setFlowOptions({ deleteWorkspaces: e.target.checked })} />
          Delete workspaces when the flow ends
        </label>
        <label className="check">
          AI agent
          <select className="input auto" value={flowOptions.provider} onChange={(e) => setFlowOptions({ provider: e.target.value })}>
            <option value="">default</option>
            {state.providers.map((p) => (
              <option key={p.name}>{p.name}</option>
            ))}
          </select>
        </label>
        <label className="check">
          Model
          <select className="input auto" value={flowOptions.model} onChange={(e) => setFlowOptions({ model: e.target.value })}>
            {['', 'sonnet', 'haiku', 'opus'].map((m) => (
              <option key={m} value={m}>{m || 'per agent'}</option>
            ))}
          </select>
        </label>
        <span className="muted small">Each step uses the task in its panel on the right.</span>
      </div>

      <FinalReport />

      <section className="panel">
        <h2>
          Flow log {fj && <StatusPill status={fj.status} />}
        </h2>
        {fj ? <LogView jobId={fj.id} /> : <div className="muted">No flow run yet in this session.</div>}
      </section>
    </>
  );
}
