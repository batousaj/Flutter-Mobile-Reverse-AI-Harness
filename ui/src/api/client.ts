import type { FlowReport, HarnessState, Job, JobLog, RunDetail, RunSummary, SdkRow } from './types';

declare global {
  interface Window {
    HARNESS_TOKEN?: string;
  }
}

// The server injects a per-launch token into index.html; `npm run dev` uses VITE_HARNESS_TOKEN.
const injected = window.HARNESS_TOKEN ?? '';
const TOKEN = injected && !injected.startsWith('__') ? injected : (import.meta.env.VITE_HARNESS_TOKEN ?? '');

/** The page can't talk to the harness: the server stopped, or it restarted with a new token. */
export class OfflineError extends Error {}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { 'X-Harness-Token': TOKEN, 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new OfflineError('The harness server is not running. Start it again with: python3 run.py ui');
  }
  const data = await res.json().catch(() => ({ error: 'bad response from the harness server' }));
  const error = (data as { error?: string }).error;
  if (res.status === 403 && error === 'bad token') {
    throw new OfflineError('The harness server was restarted. Close this window and use the one it opened.');
  }
  if (!res.ok) throw new Error(error || res.statusText);
  return data as T;
}

const q = encodeURIComponent;

export interface RunRequest {
  project: string;
  agent: string;
  task?: string;
  input?: string | null;
  model?: string | null;
  budget?: string | null;
  provider?: string | null;
  keep_workspace?: boolean;
  skip_setup?: boolean;
}

export interface FlowRequest {
  project: string;
  tasks: Record<string, string>;
  guard: boolean;
  delete_workspaces: boolean;
  provider: string | null;
  model: string | null;
}

export const api = {
  state: () => request<HarnessState>('/api/state'),
  runs: (project: string) => request<RunSummary[]>(`/api/runs?project=${q(project)}`),
  reports: (project: string) => request<FlowReport[]>(`/api/reports?project=${q(project)}`),
  run: (id: string) => request<RunDetail>(`/api/run?id=${q(id)}`),
  sdk: () => request<SdkRow[]>('/api/sdk'),
  job: (id: string, offset: number) => request<JobLog>(`/api/job?id=${q(id)}&offset=${offset}`),

  addProject: (target: string) => request<{ name: string }>('/api/projects/add', { target }),
  removeProject: (name: string) => request<object>('/api/projects/remove', { name }),
  init: (project: string) => request<Job>('/api/init', { project }),
  runStep: (r: RunRequest) => request<Job>('/api/run', r),
  runFlow: (r: FlowRequest) => request<Job>('/api/pipeline', r),
  ask: (agent: string, question: string, run: string, project: string) =>
    request<Job>('/api/ask', { agent, question, run, project }),
  stop: (id: string) => request<Job>('/api/job/stop', { id }),
  clean: (what: 'workspaces' | 'sdk' | 'all', extra: { version?: string; unused?: number } = {}) =>
    request<Job>('/api/clean', { what, ...extra }),
  testProvider: (provider: string) => request<Job>('/api/setup/test', { provider }),
  settings: (s: { provider?: string; cleanup?: { workspace: boolean; sdk: boolean } }) =>
    request<object>('/api/settings', s),
};
