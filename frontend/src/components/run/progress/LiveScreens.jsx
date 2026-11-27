/** Screens found by the crawler, newest first, in pages of a fixed grid. */
import { motion } from 'framer-motion';
import { useState } from 'react';
import { Shot } from '../../ui';
import Pager from '../../ui/Pager';

const PAGE_SIZE = 8;

export default function LiveScreens({ runId, screens, active }) {
  const [page, setPage] = useState(0);
  const ordered = [...screens].reverse();
  const pages = Math.max(1, Math.ceil(ordered.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  return (
    <section className="panel flex h-full min-h-0 flex-col gap-3 p-4">
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="section-title">Screens discovered ({screens.length})</h3>
          <p className="hint">Select a screenshot to enlarge it.</p>
        </div>
        <Pager page={current} pages={pages} onChange={setPage} previous="Newer" next="Older" />
      </div>
      {!screens.length ? (
        <p className="hint">{active ? 'The first screenshot will appear here shortly.' : 'No screens were captured.'}</p>
      ) : (
        <ul key={current} className="grid min-h-0 flex-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 lg:grid-rows-2">
          {ordered.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map((screen, i) => (
            <motion.li key={screen.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }}
              whileHover={{ y: -3 }} transition={{ delay: i * 0.02 }}
              className="card-edge flex min-h-44 flex-col rounded-md border border-hx-line bg-hx-snow p-2 lg:min-h-0">
              <div className="relative min-h-0 flex-1">
                <Shot runId={runId} path={screen.screenshot} alt={screen.title} className="!absolute inset-0 h-full" />
              </div>
              <p className="mt-1.5 truncate font-display text-sm font-medium text-hx-dark" title={`${screen.title} ${screen.path}`}>{screen.title}</p>
              <p className="hint truncate">
                {screen.controls} controls{screen.issues > 0 && <span className="text-hx-error"> · {screen.issues} accessibility issue(s)</span>}
              </p>
            </motion.li>
          ))}
        </ul>
      )}
    </section>
  );
}
