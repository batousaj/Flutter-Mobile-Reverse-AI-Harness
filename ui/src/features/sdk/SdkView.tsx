import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { SdkRow } from '../../api/types';
import { useHarness } from '../../app/HarnessContext';
import { StatusPill } from '../../components/Pill';
import { Empty, ViewHead } from '../../components/Shell';
import { ago, gb } from '../../lib/format';

export function SdkView() {
  const { state, act, notify } = useHarness();
  const [rows, setRows] = useState<SdkRow[] | null>(null);
  const jobsDone = state?.jobs.filter((j) => j.kind === 'clean' && j.status !== 'running').length ?? 0;

  useEffect(() => {
    api.sdk().then(setRows).catch((e: Error) => notify(e.message));
  }, [jobsDone, notify]);

  if (!state) return null;
  const c = state.cleanup;
  const save = (patch: Partial<typeof c>) => act(() => api.settings({ cleanup: { ...c, ...patch } }), 'Saved');

  return (
    <>
      <ViewHead title="Flutter SDK & cleanup" note={<span className="mono">{state.sdk_cache_dir}</span>}>
        <button className="btn" onClick={() => act(() => api.clean('sdk', { unused: 30 }), 'Cleaning (see Activity)')}>Delete SDKs unused for 30 days</button>
        <button className="btn" onClick={() => act(() => api.clean('workspaces'), 'Deleting workspaces (see Activity)')}>Delete run workspaces</button>
      </ViewHead>
      {!rows ? (
        <div className="muted">Measuring SDKs…</div>
      ) : !rows.length ? (
        <Empty>No Flutter SDK found yet. One is installed on demand the first time a project needs it.</Empty>
      ) : (
        <div className="tbl">
          <table>
            <thead>
              <tr><th>Version</th><th>Folder</th><th>Size</th><th>Last used</th><th>In use</th><th /></tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.path}>
                  <td className="n">{r.version}</td>
                  <td className="mono">{r.path}</td>
                  <td className="n">{gb(r.size)}</td>
                  <td>{r.last_used ? ago(r.last_used * 1000) : '—'}</td>
                  <td>{r.in_use ? <StatusPill status="running" /> : 'no'}</td>
                  <td>
                    {r.harness ? (
                      <button className="btn sm danger" disabled={r.in_use}
                        onClick={() => act(() => api.clean('sdk', { version: r.version }), 'Deleting SDK (see Activity)')}>
                        Delete
                      </button>
                    ) : (
                      <span className="muted">yours, never deleted</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <section className="panel">
        <h2>After each run</h2>
        <label className="check">
          <input type="checkbox" checked={c.workspace} onChange={(e) => save({ workspace: e.target.checked })} /> Delete the run's workspace clone
        </label>
        <label className="check">
          <input type="checkbox" checked={c.sdk} onChange={(e) => save({ sdk: e.target.checked })} /> Delete the Flutter SDK if the harness installed it
        </label>
        <p className="note">A step panel's "Keep workspace" overrides this for one run. Keep 06 and 04 workspaces while other agents need to ask them.</p>
      </section>
    </>
  );
}
