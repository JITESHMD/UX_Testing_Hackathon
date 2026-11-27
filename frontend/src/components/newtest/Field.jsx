/** A required field with a step number that turns into a tick once its value is acceptable. */
import { motion } from 'framer-motion';

const Check = () => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 6 9 17l-5-5" />
  </svg>
);

export default function Field({ id, number, label, valid, problem, help, children }) {
  return (
    <div className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3">
      <motion.span aria-hidden="true" animate={{ rotateY: valid ? 360 : 0 }} transition={{ duration: 0.5 }}
        className={`mt-7 grid h-8 w-8 place-items-center rounded-full border-2 font-display text-sm font-medium transition-colors duration-200 ${valid ? 'border-hx-blue bg-hx-blue text-hx-snow' : problem ? 'border-hx-error text-hx-error' : 'border-hx-line text-hx-slate'}`}>
        {valid ? <Check /> : number}
      </motion.span>
      <div>
        <label className="label" htmlFor={id}>{label} <span className="text-hx-error" aria-hidden="true">*</span></label>
        {children}
        <p id={`${id}-note`} className={`mt-1 min-h-5 text-xs ${problem ? 'text-hx-error' : 'text-hx-slate'}`} aria-live="polite">{problem || help}</p>
      </div>
    </div>
  );
}
