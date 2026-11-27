/** Pass, fail and blocked as one bar, with the three numbers written beside it. */
const PARTS = [['passed', 'Pass', 'bg-hx-blue'], ['failed', 'Fail', 'bg-hx-error'], ['blocked', 'Blocked', 'bg-hx-honey']];

export function VerdictCounts({ counts }) {
  return (
    <span className="flex flex-wrap gap-x-3 text-xs">
      {PARTS.map(([key, label, dot]) => (
        <span key={key} className="flex items-center gap-1 whitespace-nowrap">
          <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-sm ${dot}`} />{label} <strong className="tabular-nums">{counts[key]}</strong>
        </span>
      ))}
    </span>
  );
}

export default function VerdictBar({ counts }) {
  const total = counts.passed + counts.failed + counts.blocked;
  return (
    <span aria-hidden="true" className="flex h-2 gap-px overflow-hidden rounded-full bg-hx-light">
      {total > 0 && PARTS.map(([key, , colour]) => <span key={key} className={colour} style={{ width: `${(counts[key] / total) * 100}%` }} />)}
    </span>
  );
}
