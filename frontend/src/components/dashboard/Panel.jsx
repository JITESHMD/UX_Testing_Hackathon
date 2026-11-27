import { motion } from 'framer-motion';

/** A titled dashboard block. It grows with its content, so nothing inside is squeezed or cut off. */
export default function Panel({ title, note, action, delay = 0, className = '', children }) {
  return (
    <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay, duration: 0.3, ease: 'easeOut' }}
      className={`panel card-edge flex flex-col p-6 ${className}`}>
      <div className="mb-5 flex items-baseline justify-between gap-3">
        <div className="min-w-0">
          <h2 className="section-title">{title}</h2>
          {note && <p className="hint truncate" title={note}>{note}</p>}
        </div>
        {action}
      </div>
      <div className="flex flex-1 flex-col">{children}</div>
    </motion.section>
  );
}
