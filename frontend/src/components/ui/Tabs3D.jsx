/** Accessible tabs (arrow keys, Home, End) with a sliding selector and a smooth panel change. */
import { AnimatePresence, motion } from 'framer-motion';
import { useRef } from 'react';

export function TabBar({ tabs, current, onChange, label, idPrefix, stretch = false }) {
  const buttons = useRef({});
  const move = (event) => {
    const open = tabs.filter((t) => !t.disabled);
    const index = open.findIndex((t) => t.id === current);
    const target = {
      ArrowRight: (index + 1) % open.length, ArrowLeft: (index - 1 + open.length) % open.length,
      Home: 0, End: open.length - 1,
    }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    onChange(open[target].id);
    buttons.current[open[target].id]?.focus();
  };

  return (
    <div role="tablist" aria-label={label} onKeyDown={move} className="no-print tabbar-3d flex shrink-0 gap-1 overflow-x-auto">
      {tabs.map((tab) => {
        const selected = tab.id === current;
        return (
          <button key={tab.id} ref={(node) => { buttons.current[tab.id] = node; }} role="tab" type="button"
            id={`${idPrefix}-${tab.id}`} aria-selected={selected} tabIndex={selected ? 0 : -1} onClick={() => onChange(tab.id)}
            disabled={tab.disabled} title={tab.disabled ? 'Not available yet' : undefined}
            className={`relative whitespace-nowrap rounded-md px-4 py-2 transition-colors duration-200 font-display text-sm font-medium disabled:cursor-not-allowed ${stretch ? 'flex-1' : ''} ${selected ? 'text-hx-snow' : tab.disabled ? 'text-hx-silver' : 'text-hx-dark hover:text-hx-blue'}`}>
            {selected && (
              <motion.span layoutId={`${idPrefix}-selector`} className="tab-block absolute inset-0 rounded-md"
                transition={{ type: 'spring', stiffness: 320, damping: 34 }} />
            )}
            <span className="relative">
              {tab.label}
              {tab.count !== undefined && <span className="ml-2 tabular-nums opacity-80">{tab.count}</span>}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/** A soft cross-fade with a slight rise: the old panel fades out, then the new one settles in. */
export function TabPanel({ current, idPrefix, labelledBy, className = '', children }) {
  return (
    <div className={className}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={current} role={labelledBy ? 'region' : 'tabpanel'} aria-labelledby={labelledBy || `${idPrefix}-${current}`}
          initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0, transition: { duration: 0.28, ease: 'easeOut' } }}
          exit={{ opacity: 0, transition: { duration: 0.12, ease: 'easeIn' } }} className="h-full">
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
