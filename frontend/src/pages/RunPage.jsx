import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import AuditTab from '../components/run/AuditTab';
import DocumentTab from '../components/run/DocumentTab';
import FindingsTab from '../components/run/FindingsTab';
import OverviewTab from '../components/run/OverviewTab';
import Progress from '../components/run/Progress';
import ReplayTab from '../components/run/ReplayTab';
import ReportTab from '../components/run/ReportTab';
import TestCasesTab from '../components/run/TestCasesTab';
import ActivityFeed from '../components/run/progress/ActivityFeed';
import LiveScreens from '../components/run/progress/LiveScreens';
import PersonaLanes from '../components/run/progress/PersonaLanes';
import StepNav from '../components/run/progress/StepNav';
import RunHeader from '../components/run/RunHeader';
import { capturedScreens, currentStage } from '../lib/progress';
import { completedSteps, pipelineSteps } from '../lib/steps';
import { Alert, Empty, Loader } from '../components/ui';
import { TabPanel } from '../components/ui/Tabs3D';
import { useRun } from '../hooks/useRun';
import { isActive } from '../lib/format';

const TABS = [
  ['progress', 'Progress', () => true],
  ['personas', 'Personas', (r) => r.test_cases.length > 0],
  ['screens', 'Screens', () => true],
  ['activity', 'Activity', () => true],
  ['document', 'Document', (r) => !!r.document],
  ['tests', 'Test cases', (r) => r.test_cases.length > 0],
  ['overview', 'Results', (r) => r.results.length > 0],
  ['replay', 'Replay', (r) => r.status === 'completed'],
  ['findings', 'Findings', (r) => r.status === 'completed'],
  ['audit', 'Audit log', (r) => r.status === 'completed'],
  ['report', 'Report', (r) => r.status === 'completed'],
];
export default function RunPage() {
  const { runId } = useParams();
  const { run, events, error, reload, follow } = useRun(runId);
  const [tab, setTab] = useState('progress');
  const [replay, setReplay] = useState(null);
  const [resuming, setResuming] = useState(false);
  const [actionError, setActionError] = useState('');

  if (!run) {
    return error
      ? <Empty>{error.message} <Link to="/history" className="link">Back to history</Link></Empty>
      : <Loader block label="Loading run" />;
  }

  const openReplay = (selection) => {
    setReplay(selection);
    setTab('replay');
  };
  const cancel = async () => {
    try {
      await api.cancel(runId);
      setActionError('');
    } catch (err) {
      setActionError(err.message);
    }
  };
  const resume = async () => {
    setResuming(true);
    try {
      await api.resume(runId);
      setActionError('');
      await reload();
      follow();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setResuming(false);
    }
  };
  const visible = TABS.filter(([, , show]) => show(run));
  const current = visible.some(([id]) => id === tab) ? tab : 'progress';
  // A timeline step is enabled once its section has something to show.
  const available = new Set(TABS.filter(([, , show]) => show(run)).map(([id]) => id));
  const completed = run.status === 'completed';
  const steps = completed ? completedSteps(run.scan?.pages.length ?? screens.length,
    run.findings.length) : pipelineSteps(run, currentStage(run, events));
  const activeStep = steps.find((step) => step.sections.includes(current))?.id || 'overview';
  const fits = ['progress', 'screens', 'activity'].includes(current);
  const props = { run, reload, follow, openReplay, events, openTab: setTab };
  const screens = capturedScreens(events);
  const view = {
    progress: <Progress {...props} screens={screens} />,
    personas: <PersonaLanes run={run} events={events} follow={follow} reload={reload} />,
    screens: <LiveScreens runId={run.id} screens={screens} active={isActive(run.status)} />,
    activity: <ActivityFeed events={events} />, document: <DocumentTab {...props} />, tests: <TestCasesTab {...props} />,
    overview: <OverviewTab {...props} />, replay: <ReplayTab {...props} selection={replay} />,
    findings: <FindingsTab {...props} />, audit: <AuditTab {...props} />, report: <ReportTab {...props} />,
  }[current];

  return (
    <div data-fit={fits ? '' : undefined} className={`flex flex-col gap-3 ${fits ? 'h-full min-h-0' : ''}`}>
      <RunHeader run={run} working={isActive(run.status)} onCancel={cancel} onResume={resume} resuming={resuming}
        timeline={<StepNav steps={steps} current={current} onOpen={setTab} isAvailable={(id) => available.has(id)} />} />

      {run.engine === 'mixed' && (
        <p role="status" className="no-print shrink-0 rounded-md border border-l-4 border-hx-honey bg-hx-snow px-3 py-1.5 text-sm">
          AI was unavailable for part of this run. Results marked <strong>“Rules, not AI”</strong> came from fixed rules.
        </p>
      )}
      {run.error && current !== 'progress' && <Alert>{run.error}</Alert>}
      {error && <Alert>{error.message}</Alert>}
      {actionError && <Alert>{actionError}</Alert>}

      <TabPanel current={current} idPrefix="run" labelledBy={`run-step-${activeStep}`} className={fits ? 'min-h-0 flex-1' : ''}>
        {view}
      </TabPanel>
    </div>
  );
}
