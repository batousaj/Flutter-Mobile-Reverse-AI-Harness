# Desktop UI

React + TypeScript + Vite. The pipeline chart uses React Flow (`@xyflow/react`).
`python3 run.py ui` serves the built files in `dist/`, so end users never need Node.

```bash
npm install
npm run build                                   # writes dist/ (commit it)

# while developing (hot reload):
HARNESS_UI_TOKEN=dev python3 ../run.py ui --no-open   # backend on :8765
VITE_HARNESS_TOKEN=dev npm run dev                     # UI on :5173
```

```
src/
  main.tsx, app/            entry, App shell, global state (HarnessContext)
  api/                      typed client for the harness server (/api/*)
  hooks/                    polling, job logs, run details
  lib/                      formatting and agent labels
  components/               shared UI: TitleBar, Sidebar, StatusBar, Pill, LogView, Toast
  features/pipeline/        Pipeline view, step panel, link panel, flow model
  features/pipeline/graph/  React Flow chart: AgentNode, GuardNode, ArcEdge
  features/<view>/          Runs, Questions, Activity, Agents, AI agent, SDK & cleanup
  styles/                   colour tokens (one dark navy theme) and app styles
```
