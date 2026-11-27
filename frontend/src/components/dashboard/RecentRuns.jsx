/** Recent runs in a narrow, scrollable list with results and stage; each entry opens its details. */
import { Link } from 'react-router-dom';
import { dateTime, statusLabel } from '../../lib/format';
import { Badge } from '../ui';
import VerdictBar, { VerdictCounts } from './VerdictBar';

const host = (url) => {
  try {
    const parsed = new URL(url);
    return parsed.host + (parsed.pathname === '/' ? '' : parsed.pathname);
  } catch {
    return url;
  }
};

const stageText = (run) => {
  if (run.status === 'completed') return 'All stages done';
  if (run.status === 'failed' || run.status === 'cancelled') return `Stopped at ${run.stage}`;
  return `At ${run.stage}`;
};

export default function RecentRuns({ runs }) {
  if (!runs.length) return <p className="hint">No history yet. Start a new test.</p>;
  return (
    // The list takes the card's height without stretching it, and scrolls inside (the scrollbar is hidden).
    <div className="relative min-h-0 flex-1">
      <ul tabIndex={0} aria-label="Recent runs, scrollable" className="absolute inset-0 space-y-3 overflow-y-auto overscroll-contain px-0.5 pb-8 pt-0.5">
        {runs.map((r) => (
          <li key={r.id}>
            <Link to={`/runs/${r.id}`} className="block space-y-1.5 rounded-md border border-hx-line px-3 py-2.5 transition-colors duration-200 hover:border-hx-blue hover:bg-hx-white">
              <span className="flex items-start justify-between gap-2">
                <span className="min-w-0">
                  <span className="block truncate font-display text-sm font-medium text-hx-dark" title={`${r.project_name || ''} ${r.url}`.trim()}>{r.project_name || host(r.url)}</span>
                  <span className="block truncate text-xs text-hx-slate">{dateTime(r.created_at)}</span>
                </span>
                <Badge>{statusLabel(r.status)}</Badge>
              </span>
              {r.executions ? (
                <span className="block space-y-1">
                  <VerdictCounts counts={r} />
                  <VerdictBar counts={r} />
                </span>
              ) : <span className="block text-xs text-hx-slate">No tests executed</span>}
              <span className="block text-xs text-hx-slate">{stageText(r)} · {r.screens} screens · {r.findings} findings</span>
            </Link>
          </li>
        ))}
      </ul>
      {/* a soft fade hints that there is more below, since no scrollbar is drawn */}
      {runs.length > 3 && <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 h-8 bg-gradient-to-t from-hx-snow to-transparent" />}
    </div>
  );
}
