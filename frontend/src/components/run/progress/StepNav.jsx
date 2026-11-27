/** Connected steps that are also the run's navigation. A step is disabled until its page has something to show. */
import { motion, useReducedMotion } from 'framer-motion';

const Icon = ({ d }) => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const CIRCLE = {
  done: 'border-hx-blue bg-hx-blue text-hx-snow',
  home: 'border-hx-blue bg-hx-blue text-hx-snow',
  current: 'border-hx-blue bg-hx-snow text-hx-blue',
  stopped: 'border-hx-error bg-hx-error text-hx-snow',
  upcoming: 'border-hx-line bg-hx-snow text-hx-slate',
};
const reached = (state) => state !== 'upcoming';

export default function StepNav({ steps, current, onOpen, isAvailable }) {
  const still = useReducedMotion();
  const numbered = steps.filter((s) => s.state !== 'home');
  return (
    <nav aria-label="Run steps" className="shrink-0 overflow-x-auto px-2 py-1.5">
      <ol className="flex min-w-[52rem]">
        {steps.map((step, i) => {
          const selected = step.sections.includes(current);
          const enabled = !!step.open && isAvailable(step.open);
          return (
            <li key={step.id} className="relative flex-1">
              {i > 0 && (
                <span aria-hidden="true" className="absolute right-1/2 top-[1.1rem] h-0.5 w-full bg-hx-line">
                  <motion.span className="block h-full bg-hx-blue" initial={false}
                    animate={{ width: reached(step.state) ? '100%' : '0%' }} transition={{ duration: 0.6 }} />
                </span>
              )}
              <button type="button" id={`run-step-${step.id}`} disabled={!enabled} onClick={() => onOpen(step.open)}
                aria-current={selected ? 'page' : undefined} title={enabled ? step.title || `Open ${step.name}` : `${step.name}: nothing to show yet`}
                className={`group relative z-10 flex w-full flex-col items-center rounded-md py-0.5 transition-colors duration-200 disabled:cursor-default ${selected ? 'bg-hx-light shadow-[inset_0_-3px_0_var(--color-hx-blue)]' : enabled ? 'hover:bg-hx-white' : ''}`}>
                <span className="relative">
                  {step.state === 'current' && !step.waiting && !still && (
                    <motion.span aria-hidden="true" className="absolute inset-0 rounded-full border-2 border-hx-blue"
                      animate={{ scale: [1, 1.55], opacity: [0.7, 0] }} transition={{ repeat: Infinity, duration: 1.6 }} />
                  )}
                  <span className={`relative grid h-8 w-8 place-items-center rounded-full border-2 font-display text-sm font-medium transition-transform group-enabled:group-hover:scale-110 ${CIRCLE[step.state]}`}>
                    {step.state === 'done' ? <Icon d="M20 6 9 17l-5-5" />
                      : step.state === 'home' ? <Icon d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" />
                        : numbered.indexOf(step) + 1}
                  </span>
                </span>
                <span className={`mt-1 font-display text-sm leading-tight ${step.state === 'upcoming' ? 'text-hx-slate' : 'font-medium text-hx-dark'}`}>{step.name}</span>
                <span className="text-[0.7rem] leading-tight text-hx-slate">{step.hint}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
