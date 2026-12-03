// Shapes returned by the harness server (harness/ui/server.py).

export type RunStatus = 'ok' | 'running' | 'failed' | 'interrupted' | 'waiting' | 'stopped';
export type JobKind = 'run' | 'pipeline' | 'init' | 'ask' | 'clean' | 'setup';

export interface Project {
  name: string;
  target: string;
  exists: boolean;
  profile: boolean;
  flutter_version: string | null;
  version_source: string | null;
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  model: string;
  max_budget_usd: number;
  skills: string[];
  workspace: string;
  allowed_tools: string[];
  ask: { can_ask: string[]; max_questions?: number; answer_budget_usd?: number } | null;
  default_task: string;
  flow_task: string;
}

export interface ProviderRow {
  name: string;
  label: string;
  installed: boolean;
  verified: boolean;
  default: boolean;
  capabilities: Record<string, boolean>;
}

export interface FlowStep {
  agent: string;
  status: string;
  run: string | null;
  guard: string;
  guard_run: string | null;
}

export interface Job {
  id: string;
  kind: JobKind;
  title: string;
  project: string | null;
  status: 'running' | 'ok' | 'failed' | 'stopped';
  started: number;
  ended: number | null;
  run_ids: string[];
  steps: FlowStep[];
  agent: string | null;
  report: string | null; // pipeline only: the final flow report
}

/** A whole flow's final report: out/<project>/flow-<stamp>/ (harness/reporting/flow_report.py). */
export interface FlowReport {
  id: string;
  project: string;
  created: string;
  steps_done: number;
  cost_usd: number;
  steps: { agent: string; status: string; verdict: string | null; run: string | null }[];
  files: string[];
  unit: { run: number; passed: number; failed: number; skipped: number } | null;
  integration: { passed: number; failed: number; not_run: number } | null;
  requirements: number;
  wbs_items: number;
  url: string; // report.html
  base: string; // its folder, for the other files and report.zip
}

export interface HarnessState {
  projects: Project[];
  agents: Agent[];
  flow: string[];
  flow_input: Record<string, string>;
  providers: ProviderRow[];
  capabilities: Record<string, string>;
  cleanup: { workspace: boolean; sdk: boolean };
  jobs: Job[];
  sdk_cache_dir: string;
}

export interface RunSummary {
  id: string;
  agent: string;
  project: string;
  status: RunStatus;
  error: string | null;
  task: string | null;
  model: string | null;
  provider: string | null;
  cost_usd: number | null;
  turns: number | null;
  duration_sec: number | null;
  questions: number;
  asked: Record<string, number>;
  answers: number;
  workspace: string;
  askable: boolean;
  checked_run: string | null;
  verdict: string | null;
  headline: string;
  report: string | null;
  time: string;
}

export interface QA {
  time: string;
  from: string;
  to: string;
  peer_run: string;
  question: string;
  answer: { answer: string; evidence?: unknown; confidence: string; not_known?: unknown } | null;
  ok: boolean;
  provider: string;
  mode: string;
  error: string | null;
  cost_usd: number;
  turns: number;
  duration_sec: number;
}

export interface RunDetail {
  summary: RunSummary;
  meta: Record<string, unknown>;
  output: unknown;
  questions: QA[];
  answers: QA[];
  files: string[];
}

export interface SdkRow {
  version: string;
  path: string;
  size: number | null;
  last_used: number | null;
  in_use: boolean;
  harness: boolean;
}

export interface JobLog extends Job {
  log: string;
  offset: number;
}
