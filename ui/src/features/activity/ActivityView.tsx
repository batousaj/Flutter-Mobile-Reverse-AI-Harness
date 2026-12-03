import { useState } from 'react';
import { api } from '../../api/client';
import { useHarness } from '../../app/HarnessContext';
import { LogView } from '../../components/LogView';
import { StatusPill } from '../../components/Pill';
import { Empty, ViewHead } from '../../components/Shell';

/** Every action of this session (each one is a run.py command) with its log. */
export function ActivityView() {
  const { state, act } = useHarness();
  const jobs = state?.jobs ?? [];
  const [picked, setPicked] = useState<string | null>(null);
  const job = jobs.find((j) => j.id === picked) ?? jobs[0];

  return (
    <>
      <ViewHead title="Activity" note="each action runs one run.py command; logs are kept in runs/.ui-jobs/" />
      {!jobs.length ? (
        <Empty>Nothing has run in this session yet.</Empty>
      ) : (
        <div className="split">
          <div className="tbl">
            <table>
              <thead>
                <tr><th>Job</th><th>Status</th><th>Started</th></tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id} className={`click ${j.id === job?.id ? 'on' : ''}`} onClick={() => setPicked(j.id)}>
                    <td>{j.title}</td>
                    <td><StatusPill status={j.status} /></td>
                    <td className="n">{new Date(j.started * 1000).toLocaleTimeString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {job && (
            <section className="panel flush">
              <h2>
                {job.title} <StatusPill status={job.status} />
                <span className="sp" />
                {job.status === 'running' && (
                  <button className="btn sm danger" onClick={() => act(() => api.stop(job.id), 'Stopping…')}>Stop</button>
                )}
              </h2>
              <LogView jobId={job.id} tall />
            </section>
          )}
        </div>
      )}
    </>
  );
}
