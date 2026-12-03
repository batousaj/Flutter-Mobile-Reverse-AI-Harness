type Tone = 'ok' | 'warn' | 'bad' | 'run' | 'idle' | 'ask';

const STATUS: Record<string, [Tone, string]> = {
  ok: ['ok', 'done'],
  pass: ['ok', 'pass'],
  accept: ['ok', 'accept'],
  running: ['run', 'running'],
  waiting: ['idle', 'waiting'],
  off: ['idle', 'off'],
  failed: ['bad', 'failed'],
  fail: ['bad', 'fail'],
  interrupted: ['warn', 'interrupted'],
  stopped: ['warn', 'stopped'],
  accept_with_edits: ['warn', 'accept with edits'],
  rerun_agent: ['bad', 're-run'],
  escalate_to_human: ['bad', 'escalate'],
  high: ['ok', 'high'],
  medium: ['warn', 'medium'],
  low: ['bad', 'low'],
};

export function Pill({ tone = 'idle', children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

/** A status or verdict word from the harness, coloured by meaning. */
export function StatusPill({ status }: { status: string | null | undefined }) {
  if (!status) return <Pill>—</Pill>;
  const [tone, text] = STATUS[status] ?? ['idle', status.replace(/_/g, ' ')];
  return <Pill tone={tone}>{text}</Pill>;
}

export const statusTone = (status: string | null | undefined): Tone => (status && STATUS[status]?.[0]) || 'idle';
