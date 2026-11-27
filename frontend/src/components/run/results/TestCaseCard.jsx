import { motion } from 'framer-motion';
import { pretty } from '../../../lib/format';
import { Badge } from '../../ui';
import { overallOf, VERDICT } from './verdict';

export default function TestCaseCard({ test, personas, index, onOpen }) {
  const overall = VERDICT[overallOf(test.results)];
  const passed = test.results.filter((r) => r.verdict === 'pass').length;
  return (
    <motion.li initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.03, duration: 0.28, ease: 'easeOut' }}>
      <button type="button" onClick={onOpen} aria-label={`Open ${test.id}: ${test.title}. ${passed} of ${test.results.length} passed.`}
        className="group panel card-edge flex h-full w-full flex-col overflow-hidden text-left transition duration-200 ease-out hover:-translate-y-1 hover:border-hx-blue hover:shadow-lg active:translate-y-0 active:scale-[0.99]">
        <span className={`flex items-center justify-between px-4 py-1.5 font-display text-sm font-medium ${overall.band}`}>
          <span>{test.id}</span>
          <span>{overall.word} · {passed}/{test.results.length} passed</span>
        </span>
        <span className="flex flex-1 flex-col gap-3 p-4">
          <span className="line-clamp-2 min-h-12 font-display font-medium text-hx-dark" title={test.title}>{test.title}</span>
          {test.definition && <span><Badge>{pretty(test.definition.type)}</Badge></span>}
          <span className="space-y-1.5 border-t border-hx-line pt-2">
            {personas.map((p) => {
              const result = test.results.find((r) => r.persona_id === p.id);
              return (
                <span key={p.id} className="flex items-center justify-between gap-2 text-sm">
                  <span className="truncate">{p.name}</span>
                  {result ? <Badge tone={result.verdict} /> : <span className="hint">Not run</span>}
                </span>
              );
            })}
          </span>
          <span className="mt-auto text-right font-display text-sm font-medium text-hx-blue group-hover:underline">View steps and screens</span>
        </span>
      </button>
    </motion.li>
  );
}
