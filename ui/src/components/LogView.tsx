import { useEffect, useRef } from 'react';
import { useJobLog } from '../hooks/useJobLog';

/** Live output of one harness job; follows the end unless the user scrolled up. */
export function LogView({ jobId, tall = false }: { jobId: string | null | undefined; tall?: boolean }) {
  const { text } = useJobLog(jobId);
  const ref = useRef<HTMLPreElement>(null);
  const stick = useRef(true);

  useEffect(() => {
    const el = ref.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [text]);

  if (!jobId) return <div className="muted">Nothing has run for this yet in this session.</div>;
  return (
    <pre
      ref={ref}
      className={`log ${tall ? 'tall' : ''}`}
      onScroll={(e) => {
        const el = e.currentTarget;
        stick.current = el.scrollTop + el.clientHeight >= el.scrollHeight - 30;
      }}
    >
      {text || '…'}
    </pre>
  );
}
