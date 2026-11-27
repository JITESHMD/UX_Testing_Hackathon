/** One test case in a mode: its status, why it passed or failed, and how it was executed. */
import { AnimatePresence, motion } from 'framer-motion';
import { pretty } from '../../../lib/format';
import { plainReason, usedRulesFallback } from '../../../lib/report';
import { Badge, Shot } from '../../ui';
import { VERDICT } from '../results/verdict';

const WHY = { pass: 'Why it passed', fail: 'Why it failed', blocked: 'Why it was blocked' };

function Step({ runId, number, title, note, result, friction = [], screenshot, label }) {
  return (
    <li className="grid grid-cols-[1.75rem_minmax(0,1fr)_auto] items-start gap-3 border-b border-hx-line pb-2">
      <span className="grid h-7 w-7 place-items-center rounded-full bg-hx-blue font-display text-xs font-medium text-hx-snow">{number}</span>
      <span className="min-w-0 text-sm">
        <span className="block break-words">{title}</span>
        {note && <span className="hint block break-words">{note}</span>}
        {(result || friction.length > 0) && (
          <span className="hint block capitalize">
            {pretty(result || '')}
            {friction.length > 0 && <span className="text-hx-error"> · {friction.map(pretty).join(', ')}</span>}
          </span>
        )}
      </span>
      {screenshot ? <div className="w-24"><Shot runId={runId} path={screenshot} alt={label} className="!min-h-0 h-14" /></div> : <span />}
    </li>
  );
}

export default function CaseExecution({ runId, id, title, result, running, waitingText, liveSteps, open, onToggle }) {
  const verdict = result ? VERDICT[result.verdict] : null;
  const count = result ? result.steps.length : liveSteps.length;
  const failedChecks = result?.assertions.filter((a) => !a.passed).length || 0;

  return (
    <li className={`panel overflow-hidden border-l-4 ${verdict ? verdict.border : running ? 'border-l-hx-electric' : 'border-l-hx-line'}`}>
      <div className="space-y-2 p-4">
        <div className="flex items-start justify-between gap-3">
          <h4 className="font-display font-medium text-hx-dark">{id} · {title}</h4>
          {result ? <Badge tone={result.verdict} /> : <Badge>{running ? 'Running' : 'Waiting'}</Badge>}
        </div>

        {result ? (
          <div className="rounded-md bg-hx-light p-3 text-sm">
            <p><strong>{WHY[result.verdict]}: </strong>{plainReason(result)}</p>
            {result.assertions.length > 0 && (
              <ul className="mt-2 space-y-1">
                {result.assertions.map((a, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <Badge tone={a.passed ? 'pass' : 'fail'}>{a.passed ? 'check passed' : 'check failed'}</Badge>
                    <span className="min-w-0 break-words">{pretty(a.kind)} {a.value}<span className="hint block break-words">Found: {a.actual}</span></span>
                  </li>
                ))}
              </ul>
            )}
            {result.verdict === 'fail' && result.assertions.length > 0 && failedChecks === 0 && (
              <p className="hint mt-1">The checks matched at the end, but the persona did not complete the test.</p>
            )}
            {usedRulesFallback(result) && <p className="hint mt-2">Run by fixed rules, not AI, because the AI model was unavailable.</p>}
          </div>
        ) : <p className="hint">{running ? 'Running now. The reason appears when this test finishes.' : waitingText}</p>}

        {(result || running) && (
          <button type="button" className="link text-sm font-medium" aria-expanded={open} onClick={onToggle}>
            {open ? 'Hide execution' : 'Show execution'} ({count} step{count === 1 ? '' : 's'})
          </button>
        )}
      </div>

      <AnimatePresence initial={false}>
        {open && (result || running) && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <ol className="space-y-2 border-t border-hx-line px-4 py-3">
              {result
                ? result.steps.map((s) => (
                  <Step key={s.step} runId={runId} number={s.step} screenshot={s.screenshot} label={`${id} step ${s.step}`}
                    title={<><strong>{pretty(s.action)}</strong> {s.target && `“${s.target}”`} {s.value}</>}
                    note={s.observation} result={s.result} friction={s.friction} />
                ))
                : liveSteps.map((s) => <Step key={s.number} runId={runId} number={s.number} title={s.text} />)}
              {!count && <li className="hint">No steps recorded yet.</li>}
            </ol>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}
