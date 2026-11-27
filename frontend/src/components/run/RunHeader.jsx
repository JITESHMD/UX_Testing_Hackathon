/** One card for the whole run header: what is tested, its state and the step navigation. */
import { Link } from 'react-router-dom';
import { pretty, shownStatus, statusLabel } from '../../lib/format';
import { STAGES } from '../../lib/progress';
import { Badge, Button } from '../ui';

const STAGE_NAMES = Object.fromEntries(STAGES.map((s) => [s.id, s.name]));

const Fact = ({ label, children }) => (
  <div className="border-l border-hx-line pl-4">
    <dt className="text-xs text-hx-slate">{label}</dt>
    <dd className="m-0 mt-0.5 text-sm">{children}</dd>
  </div>
);

export default function RunHeader({ run, working, onCancel, onResume, resuming, timeline }) {
  return (
    <section className="no-print panel card-edge shrink-0 overflow-hidden">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-l-4 border-hx-blue px-4 py-2">
        <Link to="/history" aria-label="Back to history" className="press-3d rounded-md border border-hx-line bg-hx-light px-4 py-2 font-display text-sm font-medium text-hx-dark">
          Back
        </Link>
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs text-hx-slate">{run.project_name ? `Website under test: ${run.url}` : 'Website under test'}</p>
          <h1 className="truncate text-2xl" title={run.project_name || run.url}>{run.project_name || run.url}</h1>
          {run.goal && <p className="hint truncate" title={run.goal}>{run.goal}</p>}
        </div>
        <dl className="flex flex-wrap items-center gap-4">
          <Fact label="Status"><Badge>{statusLabel(run.status)}</Badge></Fact>
        </dl>
        {working && <Button variant="danger" onClick={onCancel}>Stop run</Button>}
        {!working && run.resume_from && (
          <Button onClick={onResume} disabled={resuming} title={run.resume_note}>{resuming ? 'Resuming…' : 'Resume'}</Button>
        )}
      </div>
      {!working && run.resume_from && (
        // shown on every section, so it is always clear where the run will continue
        <p role="status" className="border-t border-hx-line bg-hx-light px-4 py-1.5 text-sm">
          <strong>Resume continues at “{STAGE_NAMES[shownStatus(run.resume_from)] || pretty(run.resume_from)}”.</strong> {run.resume_note}
        </p>
      )}
      <div className="border-t border-hx-line">{timeline}</div>
    </section>
  );
}
