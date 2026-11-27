/** The activity log in pages. Page 1 always holds the newest entries; select a row to read it in full. */
import { motion } from 'framer-motion';
import { useState } from 'react';
import { AGENT_NAMES } from '../../../lib/progress';
import { Button } from '../../ui';
import Pager from '../../ui/Pager';

const PAGE_SIZE = 8;

export default function ActivityFeed({ events, filter, onClearFilter, filterName }) {
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [page, setPage] = useState(0);
  const [openRow, setOpenRow] = useState(null);
  const shown = events.filter((e) => (!filter || e.stage === filter) && (!onlyProblems || e.level !== 'info'));
  const problems = events.filter((e) => e.level !== 'info').length;
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const end = shown.length - current * PAGE_SIZE;
  const rows = shown.slice(Math.max(0, end - PAGE_SIZE), end);

  return (
    <section className="panel flex h-full min-h-0 flex-col gap-3 p-4">
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        <h3 className="section-title mr-auto">Activity{filter ? `: ${filterName}` : ''} ({shown.length})</h3>
        {filter && <Button variant="ghost" className="!px-3 !py-1" onClick={() => { onClearFilter(); setPage(0); }}>Show all steps</Button>}
        <Button variant={onlyProblems ? 'primary' : 'ghost'} className="!px-3 !py-1" aria-pressed={onlyProblems}
          onClick={() => { setOnlyProblems((v) => !v); setPage(0); }}>Warnings and errors ({problems})</Button>
        <Pager page={current} pages={pages} onChange={setPage} previous="Newer" next="Older" />
      </div>
      <ul role="log" className="flex min-h-0 flex-1 flex-col gap-1 overflow-auto">
        {!shown.length && <li className="hint">Nothing to show yet.</li>}
        {rows.map((e) => {
          const expanded = openRow === e.seq;
          return (
            <motion.li key={e.seq} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <button type="button" aria-expanded={expanded} onClick={() => setOpenRow(expanded ? null : e.seq)}
                className={`press-3d grid w-full grid-cols-[5.5rem_6.5rem_minmax(0,1fr)] items-baseline gap-3 rounded-md border border-l-4 border-hx-line px-3 py-1.5 text-left text-sm ${e.level === 'error' ? '!border-l-hx-error' : e.level === 'warning' ? '!border-l-hx-honey' : ''}`}>
                <time className="text-xs tabular-nums text-hx-slate">{new Date(e.ts).toLocaleTimeString()}</time>
                <span className="font-display text-xs font-medium text-hx-blue">{AGENT_NAMES[e.stage] || e.stage}</span>
                <span className={expanded ? 'break-words' : 'truncate'}>
                  {e.level !== 'info' && <strong>{e.level === 'error' ? 'Error: ' : 'Warning: '}</strong>}
                  {e.message}
                </span>
              </button>
            </motion.li>
          );
        })}
      </ul>
    </section>
  );
}
