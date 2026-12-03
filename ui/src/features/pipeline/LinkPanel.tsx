import { useHarness } from '../../app/HarnessContext';
import { useRunDetail } from '../../hooks/useRunDetail';
import { label } from '../../lib/agents';
import { QAItem } from '../questions/QAItem';
import type { AskLink, StepView } from './flowModel';

/** The questions sent along one ask link, from the asker's latest run. */
export function LinkPanel({ link, views, onClose }: { link: AskLink; views: Record<string, StepView>; onClose: () => void }) {
  const { state } = useHarness();
  const asker = views[link.from]?.run;
  const detail = useRunDetail(asker);
  const cfg = state?.agents.find((a) => a.id === link.from)?.ask;
  const items = detail?.questions.filter((q) => q.to === link.to) ?? [];

  return (
    <section className="panel link-panel">
      <h2>
        {label(link.from)} asks {label(link.to)}
        <span className="sp" />
        <button className="btn sm" onClick={onClose}>Close</button>
      </h2>
      <p className="note">
        While {label(link.from)} runs, it may ask {label(link.to)} up to {cfg?.max_questions ?? 5} questions with <code>run.py ask</code>.
        The harness resumes {label(link.to)}'s saved session, so it answers from what it already read; the answer comes back on the same line.
      </p>
      {!asker ? (
        <div className="muted">{label(link.from)} has not run yet.</div>
      ) : !detail ? (
        <div className="muted">Loading…</div>
      ) : items.length ? (
        items.map((q, i) => <QAItem key={i} qa={q} direction="asked" />)
      ) : (
        <div className="muted">No questions on this link in run {asker.id}.</div>
      )}
    </section>
  );
}
