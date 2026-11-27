import { useEffect, useState } from 'react';
import { isActive, shownStatus } from '../../lib/format';
import { currentStage, phaseDuration } from '../../lib/progress';
import LatestPeek from './progress/LatestPeek';
import StatusBanner from './progress/StatusBanner';

function useNow(running) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return undefined;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return now;
}

export default function Progress({ run, events, screens, openTab }) {
  const active = isActive(run.status);
  const now = useNow(active);
  const stage = currentStage(run, events);
  const approvedCount = run.test_cases.filter((c) => c.approved).length;
  // While executing, count only the personas in this execution; afterwards, everything that has results.
  const executing = shownStatus(run.status) === 'executing';
  const counted = executing ? run.results.filter((r) => run.active_persona_ids.includes(r.persona_id)) : run.results;
  const planned = executing ? approvedCount * run.active_persona_ids.length
    : isActive(run.status) ? approvedCount * run.active_persona_ids.length : counted.length;
  const testing = stage >= 4 && planned > 0;
  const metrics = testing
    ? [
      { label: 'Tests finished', value: `${counted.length}/${planned}` },
      { label: 'Passed', value: counted.filter((r) => r.verdict === 'pass').length },
      { label: 'Failed or blocked', value: counted.filter((r) => r.verdict !== 'pass').length },
    ]
    : [
      { label: 'Screens found', value: run.scan?.pages.length ?? screens.length },
      { label: 'Controls seen', value: screens.reduce((sum, s) => sum + s.controls, 0) },
      { label: stage >= 3 ? 'Test cases' : 'Accessibility issues', value: stage >= 3 ? run.test_cases.length : screens.reduce((sum, s) => sum + s.issues, 0) },
    ];

  const next = run.status === 'awaiting_approval' ? ['tests', 'Review test cases']
    : run.status === 'completed' ? ['overview', 'View results'] : null;
  const action = (
    <div className="mt-4 flex flex-wrap items-center gap-3">
      {next && (
        <button type="button" onClick={() => openTab(next[0])}
          className="rounded-md bg-hx-snow px-5 py-2.5 font-display text-sm font-medium text-hx-blue">{next[1]}</button>
      )}
      {run.test_cases.length > 0 && (
        <button type="button" onClick={() => openTab('personas')}
          className="rounded-md border border-hx-snow px-5 py-2.5 font-display text-sm font-medium text-hx-snow">Persona progress</button>
      )}
      <button type="button" onClick={() => openTab('activity')}
        className="rounded-md border border-hx-snow px-5 py-2.5 font-display text-sm font-medium text-hx-snow">Activity log</button>
      {run.document && (
        <button type="button" onClick={() => openTab('document')}
          className="rounded-md border border-hx-snow px-5 py-2.5 font-display text-sm font-medium text-hx-snow">Open functionality document</button>
      )}
    </div>
  );

  return (
    <div className="flex h-full min-h-0 flex-col gap-3">
      <div className="shrink-0">
        <StatusBanner run={run} stage={stage} active={active} duration={phaseDuration(run, events, now, active)}
          metrics={metrics} action={action} />
      </div>
      <LatestPeek runId={run.id} screen={screens.at(-1)} events={events} onOpen={openTab} />
    </div>
  );
}
