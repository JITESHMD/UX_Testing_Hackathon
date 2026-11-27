/** What the application will do after the form is sent. Select a step to read about it. */
import { AnimatePresence, motion } from 'framer-motion';
import { useState } from 'react';

const STEPS = [
  ['Sign in and explore', 'The crawler signs in with the account you give and opens the screens it can reach, taking screenshots and running accessibility checks.'],
  ['Write the document', 'It describes every screen, control and user flow it observed. You can download this as a PDF.'],
  ['Prepare test cases', 'Test cases with checks verified by code are created from what was found.'],
  ['Wait for your approval', 'You review the test cases and choose the personas. Nothing is tested until you approve.'],
  ['Test with three modes', 'The tests run in three modes: First-Time User, Elderly / Low-Vision User and Impatient Power User. Then you get results and a report.'],
];

export default function NextSteps({ ready }) {
  const [open, setOpen] = useState(-1);
  return (
    <aside aria-labelledby="next-title" className="relative flex flex-col overflow-hidden rounded-xl bg-hx-dark p-6 text-hx-snow">
      <h2 id="next-title" className="text-2xl !text-hx-snow">What happens next</h2>
      <p className="mt-1 text-sm text-hx-line">{ready ? 'You are ready. Start the crawl to begin at step 1.' : 'Complete the form, then the app takes these steps.'}</p>
      <ol className="mt-5 flex flex-1 flex-col gap-3 [perspective:900px]">
        {STEPS.map(([title, text], i) => {
          const selected = open === i;
          return (
            <motion.li key={title} className="flex flex-1" initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.07 }}>
              <motion.button type="button" aria-expanded={selected} onClick={() => setOpen(selected ? -1 : i)}
                whileHover={{ x: 4, rotateY: -4 }} whileTap={{ scale: 0.97 }}
                className={`flex w-full flex-col justify-center rounded-lg border px-4 py-2 text-left transition-colors duration-200 ${selected ? 'border-hx-electric bg-hx-black' : 'border-hx-slate hover:border-hx-bright'}`}>
                <span className="flex items-center gap-3">
                  <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full font-display text-sm font-medium ${i === 0 && ready ? 'bg-hx-electric text-hx-black' : 'bg-hx-snow text-hx-blue'}`}>{i + 1}</span>
                  <span className="font-display font-medium">{title}</span>
                </span>
                <AnimatePresence initial={false}>
                  {selected && (
                    <motion.span initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="block overflow-hidden">
                      <span className="block pl-10 pt-1 text-sm text-hx-line">{text}</span>
                    </motion.span>
                  )}
                </AnimatePresence>
              </motion.button>
            </motion.li>
          );
        })}
      </ol>
    </aside>
  );
}
