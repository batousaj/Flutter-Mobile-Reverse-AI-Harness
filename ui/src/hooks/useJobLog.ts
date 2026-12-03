import { useEffect, useState } from 'react';
import { api } from '../api/client';

interface Entry {
  text: string;
  offset: number;
  status: string | null;
  listeners: Set<() => void>;
  timer?: number;
}

// One poller per job, shared by every view that shows that job's log.
const cache = new Map<string, Entry>();

// Progress bars (git, curl) rewrite a line with \r: keep only the last version of it.
const clean = (s: string) => s.replace(/[^\n]*\r(?!\n)/g, '');

function poll(id: string, entry: Entry) {
  api
    .job(id, entry.offset)
    .then((r) => {
      const changed = Boolean(r.log) || r.status !== entry.status;
      if (r.log) {
        entry.text = clean(entry.text + r.log);
        entry.offset = r.offset;
      }
      entry.status = r.status;
      if (changed) entry.listeners.forEach((l) => l());
      const finished = r.status !== 'running' && !r.log;
      if (!finished && entry.listeners.size) entry.timer = window.setTimeout(() => poll(id, entry), 1200);
      else entry.timer = undefined;
    })
    .catch(() => {
      entry.timer = window.setTimeout(() => poll(id, entry), 3000);
    });
}

/** Live log of a harness job (`run.py` output). */
export function useJobLog(jobId: string | null | undefined): { text: string; status: string | null } {
  const [, force] = useState(0);
  useEffect(() => {
    if (!jobId) return;
    let entry = cache.get(jobId);
    if (!entry) {
      entry = { text: '', offset: 0, status: null, listeners: new Set() };
      cache.set(jobId, entry);
    }
    const listener = () => force((n) => n + 1);
    entry.listeners.add(listener);
    if (!entry.timer && entry.status !== 'ok' && entry.status !== 'failed' && entry.status !== 'stopped') poll(jobId, entry);
    return () => {
      entry!.listeners.delete(listener);
    };
  }, [jobId]);
  const e = jobId ? cache.get(jobId) : undefined;
  return { text: e?.text ?? '', status: e?.status ?? null };
}
