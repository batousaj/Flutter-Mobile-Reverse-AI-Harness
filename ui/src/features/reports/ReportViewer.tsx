import { useEffect } from 'react';
import { useHarness, type OpenReport } from '../../app/HarnessContext';
import type { RunSummary } from '../../api/types';
import { num, short } from '../../lib/agents';

const folderOf = (reportUrl: string) => reportUrl.replace(/\/report\.html$/, '');

/** A single step's report, for the viewer (the final flow report is built in FinalReport). */
export const stepReport = (r: RunSummary): OpenReport => ({
  title: `${num(r.agent)} ${short(r.agent)} report`,
  url: r.report!,
  base: folderOf(r.report!),
  note: r.id,
});

/** Download links: the page alone, or the whole folder (CSV files, output, screenshots) as a zip. */
export function ReportDownloads({ base, name }: { base: string; name: string }) {
  return (
    <>
      <a className="btn sm" href={`${base}/report.zip`} download title="report.html with every file next to it">
        ⬇ ZIP
      </a>
      <a className="btn sm" href={`${base}/report.html`} download={`${name}.html`} title="The report page (one HTML file)">
        ⬇ HTML
      </a>
    </>
  );
}

/** Opens a report inside the app, over everything else. Esc closes it. */
export function ReportViewer() {
  const { report: r, openReport } = useHarness();

  useEffect(() => {
    if (!r) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && openReport(null);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [r, openReport]);

  if (!r) return null;
  const name = r.base.split('/').pop() || 'report';
  return (
    <div className="report-overlay" onClick={() => openReport(null)}>
      <div className="report-viewer" onClick={(e) => e.stopPropagation()}>
        <div className="report-bar">
          <b className="nowrap">{r.title}</b>
          {r.note && <span className="mono muted small ellipsis">{r.note}</span>}
          <span className="sp" />
          <ReportDownloads base={r.base} name={name} />
          <button className="btn sm" onClick={() => window.open(r.url, '_blank')}>Open in browser</button>
          <button className="btn sm" onClick={() => openReport(null)} title="Close (Esc)">✕ Close</button>
        </div>
        <iframe className="report-frame" src={r.url} title={r.title} />
      </div>
    </div>
  );
}
