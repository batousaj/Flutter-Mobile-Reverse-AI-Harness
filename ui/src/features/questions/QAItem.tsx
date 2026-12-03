import type { QA } from '../../api/types';
import { StatusPill } from '../../components/Pill';
import { label } from '../../lib/agents';
import { money } from '../../lib/format';

/** One question and its answer, as logged in questions.jsonl / answers.jsonl. */
export function QAItem({ qa, direction }: { qa: QA; direction: 'asked' | 'answered' }) {
  const who = direction === 'asked' ? `→ ${label(qa.to)}` : `← from ${qa.from === 'human' ? 'you' : label(qa.from)}`;
  return (
    <div className="qa">
      <div className="q">
        {who}: {qa.question}
      </div>
      <div className="a">{qa.answer?.answer ?? qa.error ?? ''}</div>
      <div className="qa-meta">
        {qa.answer && <StatusPill status={qa.answer.confidence} />}
        <span>{qa.mode === 'resume' ? 'resumed session' : 'replayed output'}</span>
        <span className="mono">{money(qa.cost_usd)}</span>
        <span className="mono">{qa.time?.replace('T', ' ')}</span>
      </div>
    </div>
  );
}
