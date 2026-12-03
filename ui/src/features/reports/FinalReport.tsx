import { useState } from 'react';
import { useHarness } from '../../app/HarnessContext';
import type { FlowReport } from '../../api/types';
import { StatusPill } from '../../components/Pill';
import { num } from '../../lib/agents';
import { money } from '../../lib/format';
import { ReportDownloads } from './ReportViewer';

const FILE_LABELS: Record<string, string> = {
  'technology.csv': 'Technology',
  'requirements.csv': 'Requirements',
  'wbs.csv': 'WBS',
  'unit-tests.csv': 'Unit tests',
  'integration-tests.csv': 'Integration tests',
  'flow.json': 'All outputs (JSON)',
};

const when = (stamp: string) => stamp.replace(/^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})$/, '$1-$2-$3 $4:$5');

/** The whole flow's final report: written when a flow ends, newest first. */
export function FinalReport() {
  const { reports, openReport } = useHarness();
  const [showOlder, setShowOlder] = useState(false);
  const [latest, ...older] = reports;

  const open = (r: FlowReport) =>
    openReport({ title: `Final report · ${r.project}`, url: r.url, base: r.base, note: when(r.created) });

  return (
    <section className="panel final-report">
      <h2>Final report</h2>
      {!latest ? (
        <div className="muted">
          Written when "Run whole flow" ends: technology, requirements, WBS, unit and integration test results, with each step's guard verdict.
        </div>
      ) : (
        <>
          <div className="fr-head">
            <div>
              <b>{when(latest.created)}</b>
              <span className="muted small">
                {' '}· {latest.steps_done}/5 steps · {money(latest.cost_usd)}
              </span>
            </div>
            <span className="sp" />
            <button className="btn primary" onClick={() => open(latest)}>View report</button>
            <ReportDownloads base={latest.base} name={`${latest.project}-${latest.id}`} />
          </div>

          <div className="fr-steps">
            {latest.steps.map((s) => (
              <span key={s.agent} className="fr-step">
                <span className="an-num">{num(s.agent)}</span>
                <StatusPill status={s.status === 'not run' ? 'waiting' : s.status} />
                {s.verdict && <StatusPill status={s.verdict} />}
              </span>
            ))}
          </div>

          <div className="fr-stats">
            <span>Requirements <b>{latest.requirements}</b></span>
            <span>WBS items <b>{latest.wbs_items}</b></span>
            {latest.unit && (
              <span>
                Unit tests <b className="ok-text">{latest.unit.passed} passed</b> · <b className={latest.unit.failed ? 'bad-text' : ''}>{latest.unit.failed} failed</b>
              </span>
            )}
            {latest.integration && (
              <span>
                Integration <b className="ok-text">{latest.integration.passed} passed</b> · <b className={latest.integration.failed ? 'bad-text' : ''}>{latest.integration.failed} failed</b>
              </span>
            )}
          </div>

          <div className="fr-files">
            <span className="muted small">Files:</span>
            {latest.files.map((f) => (
              <a key={f} className="btn sm" href={`${latest.base}/${f}`} download>
                ⬇ {FILE_LABELS[f] ?? f}
              </a>
            ))}
          </div>

          {older.length > 0 && (
            <div className="fr-older">
              <button className="linkish" onClick={() => setShowOlder(!showOlder)}>
                {showOlder ? '▾' : '▸'} Earlier reports ({older.length})
              </button>
              {showOlder &&
                older.map((r) => (
                  <div key={r.id} className="fr-old-row">
                    <span className="mono small">{when(r.created)}</span>
                    <span className="muted small">{r.steps_done}/5 steps</span>
                    <span className="sp" />
                    <button className="btn sm" onClick={() => open(r)}>View</button>
                    <ReportDownloads base={r.base} name={`${r.project}-${r.id}`} />
                  </div>
                ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
