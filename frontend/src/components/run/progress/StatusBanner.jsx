import { AnimatePresence, motion } from 'framer-motion';
import { clock, STAGES } from '../../../lib/progress';
import Backdrop from '../../three/Backdrop';

export default function StatusBanner({ run, stage, active, duration, metrics, action }) {
  const stopped = run.status === 'failed' || run.status === 'cancelled';
  const title = run.status === 'failed' ? 'The run stopped with an error'
    : run.status === 'cancelled' ? 'The run was cancelled'
      : run.status === 'queued' ? 'Waiting to start' : STAGES[stage].title;
  const detail = stopped
    ? `It stopped during "${STAGES[stage].name}". ${run.error || ''}${run.resume_from ? ' Select Resume at the top to continue.' : ''}`
    : STAGES[stage].detail;

  return (
    <section className="relative overflow-hidden rounded-lg text-hx-snow">
      <Backdrop />
      <div className="absolute inset-0 bg-hx-black/55" />
      <div className="relative p-5">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="max-w-2xl">
            <p className="flex items-center gap-3 font-display text-sm font-medium">
              {active && <span className="loader loader-small" aria-hidden="true"><span /><span /><span /><span /><span /></span>}
              Step {stage + 1} of {STAGES.length}
            </p>
            <div aria-live="polite">
              <AnimatePresence mode="wait">
                <motion.div key={title} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>
                  <h2 className="mt-1 text-3xl">{title}</h2>
                  <p className={`mt-1 text-sm ${stopped ? 'rounded-md border-l-4 border-hx-error bg-hx-snow px-3 py-2 text-hx-black' : ''}`}>{detail}</p>
                </motion.div>
              </AnimatePresence>
            </div>
            {action}
          </div>
          <dl className="grid grid-cols-2 gap-2 sm:min-w-72">
            {[...metrics, { label: active ? 'Time elapsed' : 'Time taken', value: clock(duration) }].map((m) => (
              <div key={m.label} className="rounded-md border border-hx-snow/30 bg-hx-black/40 px-3 py-1.5">
                <dt className="text-xs">{m.label}</dt>
                <dd className="m-0 font-display text-xl font-light tabular-nums">{m.value}</dd>
              </div>
            ))}
          </dl>
        </div>

      </div>
    </section>
  );
}
