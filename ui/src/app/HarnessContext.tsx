import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, OfflineError } from '../api/client';
import type { FlowReport, HarnessState, Project, RunSummary } from '../api/types';
import { storage } from '../lib/storage';

export type View = 'pipeline' | 'runs' | 'questions' | 'activity' | 'agents' | 'provider' | 'sdk';

export interface StepForm {
  task: string;
  input: string; // 'auto' | '' | run id
  model: string;
  budget: string;
  provider: string;
  keepWorkspace: boolean;
  skipSetup: boolean;
  question: string;
}

export interface FlowOptions {
  guard: boolean;
  deleteWorkspaces: boolean;
  provider: string;
  model: string;
}

/** What the report viewer shows: a page, and the folder it lives in (for downloads). */
export interface OpenReport {
  title: string;
  url: string; // report.html
  base: string; // its folder: report.zip and the other files are here
  note?: string;
}

interface Toast {
  text: string;
  kind: 'error' | 'info';
}

interface Ctx {
  state: HarnessState | null;
  runs: RunSummary[];
  project: Project | null;
  selectProject: (name: string) => void;
  view: View;
  setView: (v: View) => void;
  step: string;
  setStep: (agent: string) => void;
  forms: Record<string, StepForm>;
  form: (agent: string) => StepForm;
  updateForm: (agent: string, patch: Partial<StepForm>) => void;
  flowOptions: FlowOptions;
  setFlowOptions: (patch: Partial<FlowOptions>) => void;
  refresh: () => Promise<void>;
  /** Runs an API call, shows a toast, refreshes state. Returns undefined on error. */
  act: <T>(call: () => Promise<T>, okText?: string) => Promise<T | undefined>;
  toast: Toast | null;
  /** Why the page can't reach the harness server, or null when it can. */
  offline: string | null;
  /** Final flow reports of the selected project, newest first. */
  reports: FlowReport[];
  /** The report open in the in-app viewer. */
  report: OpenReport | null;
  openReport: (report: OpenReport | null) => void;
  notify: (text: string, kind?: Toast['kind']) => void;
}

const HarnessContext = createContext<Ctx | null>(null);

const KEEP_BY_DEFAULT = ['06-screen-inventory', '04-ba-analyst']; // others ask these agents

export function HarnessProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<HarnessState | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [projectName, setProjectName] = useState(storage.get('project', ''));
  const [view, setView] = useState<View>('pipeline');
  const [step, setStepState] = useState(storage.get('step', '01-flutter'));
  const [forms, setForms] = useState<Record<string, StepForm>>({});
  const [flowOptions, setFlow] = useState<FlowOptions>({ guard: true, deleteWorkspaces: true, provider: '', model: '' });
  const [toast, setToast] = useState<Toast | null>(null);
  const [offline, setOffline] = useState<string | null>(null);
  const [report, openReport] = useState<OpenReport | null>(null);
  const [reports, setReports] = useState<FlowReport[]>([]);
  const toastTimer = useRef<number>();
  const projectRef = useRef(projectName);
  projectRef.current = projectName;

  const notify = useCallback((text: string, kind: Toast['kind'] = 'error') => {
    setToast({ text, kind });
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), kind === 'info' ? 2500 : 6000);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const st = await api.state();
      let name = projectRef.current;
      if (!st.projects.some((p) => p.name === name)) {
        name = st.projects[0]?.name ?? '';
        setProjectName(name);
        storage.set('project', name);
      }
      setState(st);
      setRuns(name ? await api.runs(name) : []);
      setReports(name ? await api.reports(name) : []);
      setOffline(null);
    } catch (e) {
      // Polling every 3s: a stopped server shows one banner, not a toast per poll.
      if (e instanceof OfflineError) setOffline(e.message);
      else notify((e as Error).message);
    }
  }, [notify]);

  useEffect(() => {
    refresh();
    const t = window.setInterval(refresh, 3000);
    return () => window.clearInterval(t);
  }, [refresh]);

  const selectProject = useCallback(
    (name: string) => {
      setProjectName(name);
      projectRef.current = name;
      storage.set('project', name);
      setForms({});
      refresh();
    },
    [refresh],
  );

  const setStep = useCallback((agent: string) => {
    setStepState(agent);
    storage.set('step', agent);
  }, []);

  const form = useCallback(
    (agent: string): StepForm =>
      forms[agent] ?? {
        task: state?.agents.find((a) => a.id === agent)?.flow_task ?? '',
        input: state?.flow_input[agent] ? 'auto' : '',
        model: '',
        budget: '',
        provider: '',
        keepWorkspace: KEEP_BY_DEFAULT.includes(agent),
        skipSetup: false,
        question: '',
      },
    [forms, state],
  );

  const updateForm = useCallback(
    (agent: string, patch: Partial<StepForm>) => setForms((f) => ({ ...f, [agent]: { ...form(agent), ...patch } })),
    [form],
  );

  const act = useCallback(
    async <T,>(call: () => Promise<T>, okText?: string) => {
      try {
        const r = await call();
        if (okText) notify(okText, 'info');
        await refresh();
        return r;
      } catch (e) {
        if (e instanceof OfflineError) setOffline(e.message);
        else notify((e as Error).message);
        return undefined;
      }
    },
    [notify, refresh],
  );

  const project = state?.projects.find((p) => p.name === projectName) ?? null;

  const value = useMemo<Ctx>(
    () => ({
      state, runs, project, selectProject, view, setView, step, setStep, forms, form, updateForm,
      flowOptions, setFlowOptions: (p) => setFlow((o) => ({ ...o, ...p })), refresh, act, toast, offline, reports, report, openReport, notify,
    }),
    [state, runs, project, selectProject, view, step, setStep, forms, form, updateForm, flowOptions, refresh, act, toast, offline, reports, report, notify],
  );

  return <HarnessContext.Provider value={value}>{children}</HarnessContext.Provider>;
}

export function useHarness(): Ctx {
  const ctx = useContext(HarnessContext);
  if (!ctx) throw new Error('useHarness must be used inside <HarnessProvider>');
  return ctx;
}
