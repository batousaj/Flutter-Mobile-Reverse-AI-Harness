import { useEffect, useState } from 'react';
import type { QA } from '../../api/types';
import { useHarness } from '../../app/HarnessContext';
import { StatusPill } from '../../components/Pill';
import { Empty, ViewHead } from '../../components/Shell';
import { short } from '../../lib/agents';
import { money } from '../../lib/format';
import { loadRunDetail } from '../../hooks/useRunDetail';

/** Every question any agent (or you) asked, from the answering runs' answers.jsonl. */
export function QuestionsView() {
  const { runs } = useHarness();
  const asked = runs.filter((r) => r.answers);
  const key = asked.map((r) => `${r.id}:${r.answers}`).join(',');
  const [rows, setRows] = useState<QA[] | null>(null);

  useEffect(() => {
    let live = true;
    Promise.all(asked.map(loadRunDetail))
      .then((ds) => {
        if (!live) return;
        const all = ds.flatMap((d) => d.answers);
        all.sort((a, b) => (b.time ?? '').localeCompare(a.time ?? ''));
        setRows(all);
      })
      .catch(() => live && setRows([]));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return (
    <>
      <ViewHead title="Questions between agents" note="answers.jsonl of each run that was asked" />
      {!asked.length ? (
        <Empty>No agent has been asked anything yet. 04 asks 06, and 03 asks 06 and 04, while they run; you can also ask from a step's panel.</Empty>
      ) : !rows ? (
        <div className="muted">Loading…</div>
      ) : (
        <div className="tbl">
          <table>
            <thead>
              <tr><th>When</th><th>From</th><th>To</th><th>Question</th><th>Answer</th><th>Confidence</th><th>Cost</th></tr>
            </thead>
            <tbody>
              {rows.map((q, i) => (
                <tr key={i}>
                  <td className="n">{q.time?.replace('T', ' ')}</td>
                  <td>{q.from === 'human' ? 'you' : short(q.from)}</td>
                  <td>{short(q.to)}</td>
                  <td className="wrap">{q.question}</td>
                  <td className="wrap muted">{q.answer?.answer ?? q.error ?? ''}</td>
                  <td>{q.answer && <StatusPill status={q.answer.confidence} />}</td>
                  <td className="n">{money(q.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
