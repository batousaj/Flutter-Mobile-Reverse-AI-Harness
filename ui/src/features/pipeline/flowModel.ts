// What the pipeline shows: each step's latest run, status and guard verdict,
// and the links between steps (results passed on, questions asked).
import type { HarnessState, Job, Project, RunSummary } from '../../api/types';

export interface StepView {
  agent: string;
  run: RunSummary | null;
  status: string;
  guard: string | null;
  guardRun: RunSummary | null;
  job: Job | null; // latest job that ran this step (for its live log)
}

export interface AskLink {
  from: string; // the agent that asks
  to: string; // the agent that answers
  height: number; // how high the arc rises above the cards
  fromHandle: string;
  toHandle: string;
}

export interface InputLink {
  from: string;
  to: string;
  label: string;
  arc?: boolean; // drawn under the row when the steps aren't neighbours
}

// Nested arcs, so no two cross: 04↔06 inside, 03↔04 next, 03↔06 outermost.
export const ASK_LINKS: AskLink[] = [
  { from: '04-ba-analyst', to: '06-screen-inventory', height: 70, fromHandle: 'top-l', toHandle: 'top-r' },
  { from: '03-integration-test', to: '04-ba-analyst', height: 120, fromHandle: 'top-l', toHandle: 'top-r' },
  { from: '03-integration-test', to: '06-screen-inventory', height: 175, fromHandle: 'top-r', toHandle: 'top-l' },
];

export const INPUT_LINKS: InputLink[] = [
  { from: '01-flutter', to: '06-screen-inventory', label: 'feature list' },
  { from: '06-screen-inventory', to: '04-ba-analyst', label: 'screens & features' },
  { from: '04-ba-analyst', to: '02-unit-test', label: 'requirements' },
  { from: '04-ba-analyst', to: '03-integration-test', label: 'requirements', arc: true },
];

export const SEQUENCE_LINKS: [string, string][] = [['02-unit-test', '03-integration-test']];

export const linkId = (l: { from: string; to: string }) => `${l.from}>${l.to}`;

export function flowJob(state: HarnessState | null, project: Project | null): Job | null {
  return state?.jobs.find((j) => j.kind === 'pipeline' && j.project === project?.name) ?? null;
}

export function stepViews(state: HarnessState | null, runs: RunSummary[], project: Project | null): Record<string, StepView> {
  const out: Record<string, StepView> = {};
  if (!state || !project) return out;
  const fj = flowJob(state, project);
  const byId = (id: string | null) => (id ? runs.find((r) => r.id === id) ?? null : null);

  for (const agent of state.flow) {
    const step = fj?.steps.find((s) => s.agent === agent);
    const fromFlow = Boolean(step && (fj!.status === 'running' || step.run));
    const run = fromFlow ? byId(step!.run) : runs.find((r) => r.agent === agent) ?? null;
    let guard: string | null = null;
    let guardRun: RunSummary | null = null;
    if (fromFlow) {
      guard = step!.guard === 'waiting' && step!.status !== 'ok' ? null : step!.guard;
      guardRun = byId(step!.guard_run);
    } else if (run) {
      guardRun = runs.find((r) => r.agent === '05-output-guard' && r.checked_run === run.id) ?? null;
      guard = guardRun ? guardRun.verdict ?? guardRun.status : null;
    }
    const job =
      state.jobs.find(
        (j) =>
          j.project === project.name &&
          ((j.kind !== 'pipeline' && j.agent === agent) ||
            (j.kind === 'pipeline' && j.steps.some((s) => s.agent === agent && s.status !== 'waiting'))),
      ) ?? null;
    const singleRunning = state.jobs.some((j) => j.kind === 'run' && j.agent === agent && j.project === project.name && j.status === 'running');
    out[agent] = {
      agent,
      run,
      status: singleRunning ? 'running' : fromFlow ? step!.status : run?.status ?? 'waiting',
      guard,
      guardRun,
      job,
    };
  }
  return out;
}

/** Questions the asker's latest run sent to one peer. */
export const askCount = (views: Record<string, StepView>, l: AskLink) => views[l.from]?.run?.asked?.[l.to] ?? 0;
