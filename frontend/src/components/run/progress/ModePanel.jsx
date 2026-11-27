/** Everything about one test mode: live progress on the left, its test cases and their execution on the right. */
import { useState } from 'react';
import { isActive } from '../../../lib/format';
import { personaActivity } from '../../../lib/progress';
import { Badge, Button, Card, Shot } from '../../ui';
import CaseExecution from './CaseExecution';

const BAR = { pass: 'bg-hx-blue', fail: 'bg-hx-error', blocked: 'bg-hx-honey' };

/** What one persona is doing, worked out from its saved results and the activity log. */
export function modeProgress(run, events, persona, tests) {
  const results = run.results.filter((r) => r.persona_id === persona.id);
  const inThisRun = isActive(run.status) && run.active_persona_ids.includes(persona.id);
  const activity = personaActivity(events, persona.name);
  const current = inThisRun ? activity.current : null;
  // While running, the mode covers the approved tests; afterwards, the tests this persona really ran.
  const ids = inThisRun || !results.length ? tests.map((t) => t.id) : results.map((r) => r.test_case_id);
  const finished = ids.filter((id) => results.some((r) => r.test_case_id === id)).length;
  const done = ids.length > 0 && finished === ids.length;
  const state = inThisRun ? (done ? 'Finished' : current || finished ? 'Running' : 'Waiting to start')
    : results.length ? 'Finished' : 'Not run yet';
  return { results, inThisRun, activity, current, ids, finished, state };
}

/** Steps already logged for a test that is still running. */
function liveStepsFor(activity, name, testId) {
  const prefix = `${name.split(',')[0]} ${testId} step `;
  return activity.events.filter((e) => e.message.startsWith(prefix)).map((e) => {
    const [, number, text] = /^(\d+): (.*)$/.exec(e.message.slice(prefix.length)) || [null, '', e.message];
    return { number: Number(number), text };
  });
}

export default function ModePanel({ run, events, persona, tests, working, locked, busy, onRun }) {
  const [showLog, setShowLog] = useState(false);
  const [openState, setOpenState] = useState({});
  const { results, inThisRun, activity, current, ids, finished, state } = modeProgress(run, events, persona, tests);

  const title = (id) => run.test_cases.find((t) => t.id === id)?.title || id;
  const count = (verdict) => results.filter((r) => r.verdict === verdict).length;
  const earlierName = results.find((r) => r.persona_name !== persona.name)?.persona_name;
  const shot = current?.step
    ? `exec/${current.testId}/${persona.id}/step_${String(current.step).padStart(2, '0')}.webp`
    : results.at(-1)?.final_screenshot;
  // the running test is open unless the viewer closed it
  const isOpen = (id) => openState[id] ?? current?.testId === id;

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
      <Card className="card-edge space-y-3 lg:sticky lg:top-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="font-display font-medium text-hx-dark">{persona.name}</h3>
            <p className="hint">Focus: {persona.focus}</p>
          </div>
          <Badge>{state}</Badge>
        </div>
        {earlierName && (
          <p className="rounded-md border border-l-4 border-hx-honey px-2 py-1 text-xs">Old results from “{earlierName}”. Run again to replace them.</p>
        )}
        <div>
          <div className="flex justify-between text-sm">
            <span>{finished} of {ids.length} tests</span>
            <span className="tabular-nums">{ids.length ? Math.round((finished / ids.length) * 100) : 0}%</span>
          </div>
          <div className="mt-1 flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-hx-light">
            {ids.map((id) => {
              const result = results.find((r) => r.test_case_id === id);
              return (
                <span key={id} className="flex-1">
                  {result && <span className={`block h-full ${BAR[result.verdict]}`} />}
                  {!result && current?.testId === id && <span className="progress-sweep block h-full w-1/2 bg-hx-electric" />}
                </span>
              );
            })}
          </div>
          <p className="hint mt-1">{count('pass')} passed · {count('fail')} failed · {count('blocked')} blocked</p>
        </div>
        <div aria-live="polite" className="rounded-md bg-hx-light p-2">
          <p className="break-words text-sm">
            {current ? <><strong>{current.testId}</strong>{current.step ? `, step ${current.step}: ` : ': '}{current.action}</>
              : inThisRun ? 'Waiting for the next test.'
                : results.length ? 'Last screen of the final test.' : 'This persona has not run yet.'}
          </p>
          <Shot runId={run.id} path={shot} alt={`${persona.name}: latest screen`} className="mt-2 h-48" />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={working || locked || busy || !tests.length} onClick={() => onRun([persona.id])}>
            {results.length ? 'Run again' : 'Run this persona'}
          </Button>
          <Button variant="ghost" aria-pressed={showLog} onClick={() => setShowLog((v) => !v)}>{showLog ? 'Hide activity' : 'Show activity'}</Button>
        </div>
        {showLog && (
          <ol className="max-h-56 space-y-1 overflow-auto rounded-md bg-hx-light p-2 text-xs">
            {activity.events.map((e) => <li key={e.seq} className="break-words">{new Date(e.ts).toLocaleTimeString()} · {e.message}</li>)}
            {!activity.events.length && <li>No activity for this persona in the latest execution.</li>}
          </ol>
        )}
      </Card>

      <section aria-label={`Test cases for ${persona.name}`}>
        <h3 className="section-title mb-2">Test cases and execution</h3>
        <ul className="space-y-3">
          {ids.map((id) => {
            const result = results.find((r) => r.test_case_id === id);
            const running = !result && current?.testId === id;
            return (
              <CaseExecution key={id} runId={run.id} id={id} title={title(id)} result={result} running={running}
                waitingText={inThisRun ? 'Waiting for the tests before it to finish.' : 'This test has not been run by this persona.'}
                liveSteps={running ? liveStepsFor(activity, persona.name, id) : []}
                open={isOpen(id)} onToggle={() => setOpenState((s) => ({ ...s, [id]: !isOpen(id) }))} />
            );
          })}
          {!ids.length && <li className="hint">No test cases selected.</li>}
        </ul>
      </section>
    </div>
  );
}
