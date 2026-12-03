import { useState } from 'react';
import { useResizable } from '../hooks/useResizable';
import { api } from '../api/client';
import { useHarness, type View } from '../app/HarnessContext';
import { Pill } from './Pill';

export function TitleBar() {
  const { project, state } = useHarness();
  const provider = state?.providers.find((p) => p.default);
  return (
    <header className="titlebar">
      <span className="brand">Agent Harness</span>
      {project && (
        <span className="muted ellipsis" title={project.target}>
          {project.name} · {project.target}
        </span>
      )}
      <span className="sp" />
      {provider && (
        <Pill tone={provider.verified ? 'ok' : 'warn'}>
          {provider.name} · {provider.verified ? 'verified' : 'unverified'}
        </Pill>
      )}
    </header>
  );
}

const PROJECT_VIEWS: [View, string][] = [
  ['pipeline', 'Pipeline'],
  ['runs', 'Runs'],
  ['questions', 'Questions'],
];
const HARNESS_VIEWS: [View, string][] = [
  ['activity', 'Activity'],
  ['agents', 'Agents'],
  ['provider', 'AI agent'],
  ['sdk', 'SDK & cleanup'],
];

export function Sidebar() {
  const { state, runs, project, selectProject, view, setView, act, notify } = useHarness();
  const [path, setPath] = useState('');
  const [confirming, setConfirming] = useState<string | null>(null);
  const width = useResizable('sideWidth', 230, 180, 520);
  const running = state?.jobs.filter((j) => j.status === 'running').length ?? 0;
  const counts: Partial<Record<View, string>> = {
    runs: runs.length ? String(runs.length) : '',
    questions: String(runs.reduce((n, r) => n + r.answers, 0) || ''),
    activity: running ? `${running} running` : '',
  };

  const add = async () => {
    if (!path.trim()) return notify('Paste the folder path of a Flutter app');
    const r = await act(() => api.addProject(path.trim()), 'Project added');
    if (r) {
      selectProject(r.name);
      setPath('');
    }
  };

  const remove = async (name: string) => {
    setConfirming(null);
    // Deletes the harness's data for it (runs, reports, profile); the project's own folder stays.
    await act(() => api.removeProject(name), `Removed ${name} and its runs and reports`);
  };

  const nav = (items: [View, string][]) => (
    <nav className="nav">
      {items.map(([v, text]) => (
        <button key={v} className={view === v ? 'on' : ''} onClick={() => setView(v)}>
          {text}
          <span className="n">{counts[v]}</span>
        </button>
      ))}
    </nav>
  );

  return (
    <div className="side-wrap">
      <aside className="side" style={{ width: width.value }} {...width.attrs}>
        <div>
          <div className="label">Projects</div>
          <div className="projlist">
            {state?.projects.map((p) => (
              <div key={p.name} role="button" tabIndex={0} className={`proj ${p.name === project?.name ? 'on' : ''}`}
                onClick={() => selectProject(p.name)} onKeyDown={(e) => e.key === 'Enter' && selectProject(p.name)}>
                <button className="proj-x" title="Remove the project and its runs and reports (its source folder is kept)"
                  onClick={(e) => { e.stopPropagation(); setConfirming(p.name); }}>×</button>
                <b>{p.name}</b>
                <span className="mono ellipsis" title={p.target}>
                  {p.target}
                </span>
                <span className="mono">Flutter {p.flutter_version ?? '?'}</span>
                {!p.exists ? <Pill tone="bad">folder missing</Pill> : p.profile ? <Pill tone="ok">profile ready</Pill> : <Pill tone="warn">no profile</Pill>}
                {confirming === p.name && (
                  <div className="proj-confirm" onClick={(e) => e.stopPropagation()}>
                    <span>Remove this project and delete its runs, reports and profile? The project's source folder is not touched.</span>
                    <div className="row">
                      <button className="btn sm danger" onClick={() => remove(p.name)}>Remove</button>
                      <button className="btn sm" onClick={() => setConfirming(null)}>Cancel</button>
                    </div>
                  </div>
                )}
              </div>
            ))}
            {state && !state.projects.length && <div className="muted small pad">No project yet. Add a Flutter app folder below.</div>}
          </div>
        </div>
        <div className="addproj">
          <input className="input mono" value={path} placeholder="/path/to/flutter-app" onChange={(e) => setPath(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && add()} />
          <button className="btn sm" onClick={add}>+ Add project</button>
        </div>
        <div>
          <div className="label">Project</div>
          {nav(PROJECT_VIEWS)}
        </div>
        <div>
          <div className="label">Harness</div>
          {nav(HARNESS_VIEWS)}
        </div>
      </aside>
      {/* outside the scrolling aside so it stays full height */}
      <div className="side-resize" title="Drag to resize · double-click to reset" {...width.handle} />
    </div>
  );
}

export function StatusBar() {
  const { state, offline } = useHarness();
  if (offline) return <footer className="statusbar offline">● Disconnected from the harness server</footer>;
  if (!state) return <footer className="statusbar">Connecting to the harness…</footer>;
  const running = state.jobs.filter((j) => j.status === 'running').length;
  return (
    <footer className="statusbar">
      <span>{running ? `● ${running} job(s) running` : '○ idle'}</span>
      <span>
        Cleanup after runs: workspace {state.cleanup.workspace ? 'on' : 'off'}, SDK {state.cleanup.sdk ? 'on' : 'off'}
      </span>
      <span>Costs are API-price estimates; with a claude.ai plan they count against plan usage</span>
    </footer>
  );
}

/** Shown while the harness server can't be reached; clears itself once polling succeeds again. */
export function OfflineBanner() {
  const { offline } = useHarness();
  if (!offline) return null;
  return (
    <div className="offline-banner">
      <b>Disconnected</b>
      <span>{offline}</span>
    </div>
  );
}

export function Toast() {
  const { toast } = useHarness();
  if (!toast) return null;
  return <div className={`toast ${toast.kind}`}>{toast.text}</div>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>;
}

export function ViewHead({ title, note, children }: { title: string; note?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="head">
      <h1>{title}</h1>
      {note && <span className="muted">{note}</span>}
      <span className="sp" />
      {children}
    </div>
  );
}
