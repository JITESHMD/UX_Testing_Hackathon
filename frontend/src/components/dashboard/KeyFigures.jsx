/** The four numbers that matter most, each with the context needed to read it. */
import { motion } from 'framer-motion';

const number = (value) => value.toLocaleString();

export default function KeyFigures({ stats }) {
  const t = stats.totals;
  const urgent = stats.severities.critical + stats.severities.high;
  const passRate = t.executions ? Math.round((stats.verdicts.pass / t.executions) * 100) : null;
  const figures = [
    {
      label: 'Pass rate', value: passRate === null ? '–' : `${passRate}%`, accent: 'border-l-hx-blue',
      detail: t.executions ? `${number(stats.verdicts.pass)} of ${number(t.executions)} test executions passed` : 'No tests run yet',
      bar: passRate,
    },
    {
      label: 'Critical and high problems', value: number(urgent), accent: urgent ? 'border-l-hx-error' : 'border-l-hx-blue',
      detail: `out of ${number(t.findings)} findings in total`,
    },
    {
      label: 'Test runs', value: number(t.runs), accent: 'border-l-hx-bright',
      detail: `${t.sites} website(s) · ${stats.statuses.completed || 0} completed · ${stats.statuses.failed || 0} failed`,
    },
    {
      label: 'Coverage', value: number(t.screens), accent: 'border-l-hx-electric',
      detail: `screens captured · ${number(t.controls)} controls · ${number(t.test_cases)} test cases`,
    },
  ];
  return (
    <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
      {figures.map((f, i) => (
        <motion.li key={f.label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} whileHover={{ y: -3 }}
          transition={{ delay: i * 0.04, duration: 0.28 }} className={`panel card-edge flex flex-col border-l-4 px-5 py-4 ${f.accent}`}>
          <p className="font-display text-xs font-medium text-hx-slate">{f.label}</p>
          <p className="mt-1 font-display text-4xl font-light leading-tight text-hx-dark">{f.value}</p>
          {f.bar !== undefined && f.bar !== null && (
            <span aria-hidden="true" className="mt-2 block h-1.5 rounded-full bg-hx-light">
              <span className="block h-1.5 rounded-full bg-hx-blue" style={{ width: `${f.bar}%` }} />
            </span>
          )}
          <p className="mt-auto pt-2 text-sm leading-snug text-hx-slate">{f.detail}</p>
        </motion.li>
      ))}
    </ul>
  );
}
