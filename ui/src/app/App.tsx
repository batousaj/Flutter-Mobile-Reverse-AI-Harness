import { useHarness, type View } from './HarnessContext';
import { OfflineBanner, Sidebar, StatusBar, TitleBar, Toast } from '../components/Shell';
import { ActivityView } from '../features/activity/ActivityView';
import { AgentsView } from '../features/agents/AgentsView';
import { PipelineView } from '../features/pipeline/PipelineView';
import { StepPanel } from '../features/pipeline/StepPanel';
import { ProviderView } from '../features/provider/ProviderView';
import { QuestionsView } from '../features/questions/QuestionsView';
import { ReportViewer } from '../features/reports/ReportViewer';
import { RunsView } from '../features/runs/RunsView';
import { SdkView } from '../features/sdk/SdkView';

const VIEWS: Record<View, () => JSX.Element | null> = {
  pipeline: PipelineView,
  runs: RunsView,
  questions: QuestionsView,
  activity: ActivityView,
  agents: AgentsView,
  provider: ProviderView,
  sdk: SdkView,
};

export function App() {
  const { view, project } = useHarness();
  const Current = VIEWS[view];
  const withPanel = view === 'pipeline' && Boolean(project);
  return (
    <div className="app">
      <TitleBar />
      <div className={`body ${withPanel ? '' : 'no-panel'}`}>
        <Sidebar />
        <main className="main">
          <Current />
        </main>
        {withPanel && <StepPanel />}
      </div>
      <StatusBar />
      <ReportViewer />
      <OfflineBanner />
      <Toast />
    </div>
  );
}
