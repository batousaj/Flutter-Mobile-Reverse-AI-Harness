import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { RunDetail, RunSummary } from '../api/types';

const cache = new Map<string, RunDetail>();
// A run's detail changes while it runs or when it is asked: key the cache on that.
const keyOf = (r: RunSummary) => `${r.id}:${r.status}:${r.questions}:${r.answers}`;

export async function loadRunDetail(run: RunSummary): Promise<RunDetail> {
  const key = keyOf(run);
  const hit = cache.get(key);
  if (hit) return hit;
  const d = await api.run(run.id);
  cache.set(key, d);
  return d;
}

export function useRunDetail(run: RunSummary | null | undefined): RunDetail | null {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const key = run ? keyOf(run) : '';
  useEffect(() => {
    let live = true;
    setDetail(run ? cache.get(keyOf(run)) ?? null : null);
    if (run) loadRunDetail(run).then((d) => live && setDetail(d)).catch(() => undefined);
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return detail;
}
