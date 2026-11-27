/** One persona's decision on one test: final screen with the verdict, why, the checks and every step. */
import { motion } from 'framer-motion';
import { useState } from 'react';
import { pretty } from '../../../lib/format';
import { Badge, Button, Shot } from '../../ui';
import Pager from '../../ui/Pager';
import { VERDICT } from './verdict';

const PAGE_SIZE = 5;

export default function PersonaResultCard({ runId, persona, result, onReplay, index }) {
  const [page, setPage] = useState(0);
  const verdict = VERDICT[result?.verdict || 'none'];
  const steps = result?.steps || [];
  const pages = Math.max(1, Math.ceil(steps.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);

  return (
    <motion.li initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.07, duration: 0.3 }}
      className={`panel card-edge flex flex-col overflow-hidden border-t-4 ${verdict.border}`}>
      <div className="px-4 py-2">
        <h3 className="font-display font-medium text-hx-dark">{persona.name}</h3>
      </div>

      {/* final screen, stamped with the decision */}
      <div className="relative mx-4">
        <Shot runId={runId} path={result?.final_screenshot} alt={`Final screen seen by ${persona.name}`} className="h-48" />
        <span className={`pointer-events-none absolute left-2 top-2 rounded-md px-3 py-1 font-display text-sm font-semibold shadow-lg ${verdict.band}`}>
          {verdict.word}
        </span>
      </div>
      <p className="hint px-4 pt-1">Final screen</p>

      {!result ? <p className="p-4 text-sm">This persona has not run this test case.</p> : (
        <div className="flex flex-1 flex-col gap-3 p-4 pt-2">
          <p className="rounded-md bg-hx-light p-2 text-sm"><strong>Decision: </strong>{result.reason}</p>

          <div>
            <h4 className="label">Checks (verified by code)</h4>
            <ul className="space-y-1">
              {result.assertions.map((a, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  <Badge tone={a.passed ? 'pass' : 'fail'} />
                  <span className="min-w-0 break-words">
                    {pretty(a.kind)} {a.value}
                    <span className="hint block break-words">Actual: {a.actual}</span>
                  </span>
                </li>
              ))}
              {!result.assertions.length && <li className="hint">No checks could be run.</li>}
            </ul>
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between gap-2">
              <h4 className="label !mb-0">Steps taken ({steps.length})</h4>
              <Pager page={current} pages={pages} onChange={setPage} />
            </div>
            <ol className="space-y-2">
              {steps.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map((s) => (
                <li key={s.step} className="grid grid-cols-[1.75rem_minmax(0,1fr)_5rem] items-start gap-2 border-b border-hx-line pb-2">
                  <span className="grid h-7 w-7 place-items-center rounded-full bg-hx-blue font-display text-xs font-medium text-hx-snow">{s.step}</span>
                  <span className="min-w-0 text-sm">
                    <span className="block truncate" title={`${s.action} ${s.target}`}>
                      <strong>{pretty(s.action)}</strong> {s.target && `“${s.target}”`}
                    </span>
                    <span className="hint block line-clamp-2" title={s.observation}>{s.observation}</span>
                    <span className="hint block capitalize">
                      {pretty(s.result)}
                      {s.friction.length > 0 && <span className="text-hx-error"> · {s.friction.map(pretty).join(', ')}</span>}
                    </span>
                  </span>
                  <Shot runId={runId} path={s.screenshot} alt={`Step ${s.step} of ${persona.name}`} className="!min-h-0 h-12" />
                </li>
              ))}
              {!steps.length && <li className="hint">No steps were recorded.</li>}
            </ol>
          </div>

          <Button variant="ghost" className="mt-auto" onClick={onReplay}>Watch full replay</Button>
        </div>
      )}
    </motion.li>
  );
}
