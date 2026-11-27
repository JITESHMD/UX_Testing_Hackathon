import { motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { Alert, Badge, Empty, Loader } from '../components/ui';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import Pager from '../components/ui/Pager';
import { dateTime, isActive, statusLabel } from '../lib/format';

const PAGE_SIZE = 9;
const FILTERS = [
  ['all', 'All statuses', () => true],
  ['completed', 'Completed', (r) => r.status === 'completed'],
  ['progress', 'In progress', (r) => statusLabel(r.status) === 'in progress'],
  ['cancelled', 'Cancelled', (r) => r.status === 'cancelled'],
  ['failed', 'Failed', (r) => r.status === 'failed'],
];

/* The stripe supports the status text; it is never the only signal. */
const STRIPE = { completed: 'bg-hx-blue', failed: 'bg-hx-error', cancelled: 'bg-hx-silver', 'in progress': 'bg-hx-electric' };

const TrashIcon = () => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 6h18M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M10 11v6M14 11v6" />
  </svg>
);

const hostOf = (url) => {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
};

/** The card opens the run's details; status and delete sit together in its top corner. */
function RunCard({ run, index, onDelete }) {
  const working = isActive(run.status);
  const label = statusLabel(run.status);
  return (
    <motion.li initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="relative"
      transition={{ delay: index * 0.03, duration: 0.28, ease: 'easeOut' }}>
      <Link to={`/runs/${run.id}`} aria-label={`Open details: ${run.project_name || run.url}, ${label}, ${dateTime(run.created_at)}`}
        className="group panel card-edge relative flex h-full flex-col overflow-hidden p-4 pt-5 transition duration-200 ease-out hover:-translate-y-1 hover:border-hx-blue hover:shadow-lg active:translate-y-0 active:scale-[0.99]">
        <span aria-hidden="true" className={`absolute inset-x-0 top-0 h-1.5 ${STRIPE[label]}`} />
        {/* the right-hand space is kept for the status and delete controls */}
        <span className="block min-w-0 pr-40">
          <span className="block truncate font-display text-lg font-medium text-hx-dark" title={run.project_name || run.url}>{run.project_name || hostOf(run.url)}</span>
          <span className="hint block truncate">{run.url}</span>
        </span>
        <span className="mt-2 line-clamp-2 min-h-10 text-sm" title={run.error || run.goal}>
          {run.status === 'failed' && run.error ? <span className="text-hx-error">{run.error}</span> : run.goal || 'No test goal given'}
        </span>
        <span className="mt-3 flex items-end justify-between gap-3 border-t border-hx-line pt-2">
          <span className="text-xs text-hx-slate">{dateTime(run.created_at)}</span>
          <span className="whitespace-nowrap font-display text-sm font-medium text-hx-blue group-hover:underline">View details</span>
        </span>
      </Link>
      {/* outside the link: a button must not sit inside it */}
      <div className="absolute right-4 top-5 flex items-center gap-2">
        <Badge>{label}</Badge>
        <button type="button" onClick={() => onDelete(run)} disabled={working}
          aria-label={`Delete run: ${run.url}, ${dateTime(run.created_at)}`}
          title={working ? 'Stop this run before deleting it' : 'Delete this run'}
          className="press-3d grid h-8 w-8 place-items-center rounded-md border border-hx-line bg-hx-snow text-hx-slate hover:border-hx-error hover:text-hx-error disabled:cursor-not-allowed disabled:opacity-40">
          <TrashIcon />
        </button>
      </div>
    </motion.li>
  );
}

export default function HistoryPage() {
  const [runs, setRuns] = useState(null);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [page, setPage] = useState(0);
  const [target, setTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');

  const close = () => {
    setTarget(null);
    setDeleteError('');
  };
  const remove = async () => {
    setDeleting(true);
    setDeleteError('');
    try {
      await api.deleteRun(target.id);
      setRuns((all) => all.filter((r) => r.id !== target.id));
      close();
    } catch (err) {
      setDeleteError(err.message);
    } finally {
      setDeleting(false);
    }
  };

  useEffect(() => {
    let alive = true;
    api.listRuns().then((r) => alive && setRuns(r)).catch((e) => alive && setError(e.message));
    return () => { alive = false; };
  }, []);

  const matches = FILTERS.find(([id]) => id === filter)[2];
  const text = search.trim().toLowerCase();
  const shown = (runs || []).filter((r) => matches(r) && (!text || `${r.project_name || ''} ${r.url} ${r.goal}`.toLowerCase().includes(text)));
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="mr-auto">
          <h1 className="page-title">History</h1>
          {runs && <p className="hint">{shown.length} of {runs.length} test run(s). Select a card to open its details.</p>}
        </div>
        <input type="search" aria-label="Search history" placeholder="Search project or website" className="input !w-64"
          value={search} onChange={(e) => { setSearch(e.target.value); setPage(0); }} />
        <select aria-label="Filter by status" className="input !w-52" value={filter}
          onChange={(e) => { setFilter(e.target.value); setPage(0); }}>
          {FILTERS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </div>
      {error && <Alert>{error}</Alert>}
      {!runs && !error && <Loader block label="Loading history" />}
      {runs && !runs.length && <Empty>No history yet. <Link className="link" to="/new">Start a new test</Link></Empty>}
      {runs?.length > 0 && !shown.length && <Empty>Nothing matches your search or filter.</Empty>}
      <ul key={`${current}-${filter}`} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {shown.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map((run, i) => <RunCard key={run.id} run={run} index={i} onDelete={setTarget} />)}
      </ul>
      <Pager page={current} pages={pages} onChange={setPage} previous="Newer" next="Older" />
      {target && (
        <ConfirmDialog title="Delete this run?" confirmLabel="Delete permanently" busy={deleting} error={deleteError}
          onConfirm={remove} onCancel={close}>
          <p className="break-all"><strong>{target.project_name || target.url}</strong><br />{target.project_name && <>{target.url}<br /></>}{dateTime(target.created_at)}</p>
          <p>Its screenshots, functionality document, test cases, results, findings and activity history will be removed.
            This cannot be undone. Download anything you need first.</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
