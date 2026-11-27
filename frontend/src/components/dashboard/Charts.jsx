/** Flat charts in brand colours. Every value is also written as text, so colour is never the only signal. */
import { motion } from 'framer-motion';

const RESULTS = [
  ['pass', 'Passed', 'var(--color-hx-blue)', 'bg-hx-blue'],
  ['fail', 'Failed', 'var(--color-hx-error)', 'bg-hx-error'],
  ['blocked', 'Blocked', 'var(--color-hx-honey)', 'bg-hx-honey'],
];
const SEVERITY = [
  ['critical', 'Critical', 'bg-hx-error'], ['high', 'High', 'bg-hx-honey'],
  ['medium', 'Medium', 'bg-hx-canary'], ['low', 'Low', 'bg-hx-bright'],
];

/** Parts of a whole: three slices, with the legend carrying the numbers. */
export function ResultDonut({ verdicts, total }) {
  let start = 0;
  const slices = RESULTS.map(([key, , colour]) => {
    const share = total ? (verdicts[key] / total) * 100 : 0;
    const slice = `${colour} ${start}% ${start + share}%`;
    start += share;
    return slice;
  });
  const background = total ? `conic-gradient(${slices.join(', ')})` : 'var(--color-hx-light)';
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-6">
      <motion.div initial={{ rotate: -60, scale: 0.85 }} animate={{ rotate: 0, scale: 1 }} transition={{ duration: 0.5 }}
        aria-hidden="true" className="grid h-36 w-36 shrink-0 place-items-center rounded-full" style={{ background }}>
        <span className="h-24 w-24 rounded-full bg-hx-snow" />
      </motion.div>
      <dl className="w-full max-w-xs space-y-2">
        {RESULTS.map(([key, label, , dot]) => (
          <div key={key} className="flex items-center gap-2 text-sm">
            <span aria-hidden="true" className={`h-3 w-3 rounded-sm ${dot}`} />
            <dt className="flex-1">{label}</dt>
            <dd className="m-0 font-display text-lg font-light tabular-nums text-hx-dark">{verdicts[key]}</dd>
            <dd className="m-0 w-10 text-right text-xs tabular-nums text-hx-slate">{total ? Math.round((verdicts[key] / total) * 100) : 0}%</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function SeverityColumns({ severities }) {
  const largest = Math.max(1, ...Object.values(severities));
  return (
    <ul className="flex min-h-52 flex-1 items-stretch gap-4 pt-6">
      {SEVERITY.map(([key, label, colour], i) => (
        <li key={key} className="flex flex-1 flex-col items-center" title={`${label}: ${severities[key]}`}>
          <span className="relative w-full flex-1 border-b border-hx-line">
            <motion.span className={`absolute inset-x-[18%] bottom-0 rounded-t-sm ${colour}`} initial={{ height: 0 }}
              animate={{ height: `${(severities[key] / largest) * 80}%` }} transition={{ delay: 0.1 + i * 0.07, duration: 0.55 }}>
              <span className="absolute inset-x-0 -top-6 text-center font-display text-base font-light tabular-nums text-hx-dark">{severities[key]}</span>
            </motion.span>
          </span>
          <span className="mt-1 text-xs">{label}</span>
        </li>
      ))}
    </ul>
  );
}
