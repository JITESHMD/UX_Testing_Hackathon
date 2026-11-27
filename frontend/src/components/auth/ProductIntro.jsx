/** What the application does, shown beside the sign-in card. */
import { motion } from 'framer-motion';

const STEPS = [
  ['Explore', 'Signs in to your website and opens the screens it can reach.'],
  ['Document', 'Writes a functionality document you can download as a PDF.'],
  ['Test', 'Runs the test cases you approve, with screenshots as evidence.'],
  ['Report', 'Ranks the problems found, with evidence and suggested fixes.'],
];

const PERSONAS = [
  ['First-Time User', 'Learnability', 'Unclear labels, jargon and confusing flows'],
  ['Elderly / Low-Vision User', 'Accessibility', 'Small text, tiny buttons and keyboard problems'],
  ['Impatient Power User', 'Efficiency', 'Extra steps, long forms and slow responses'],
];

const rise = (delay) => ({
  initial: { opacity: 0, y: 14 }, animate: { opacity: 1, y: 0 }, transition: { delay, duration: 0.4, ease: 'easeOut' },
});

export default function ProductIntro() {
  return (
    <div className="space-y-5 text-hx-snow">
      <motion.div {...rise(0)}>
        <h1 className="text-4xl sm:text-5xl">UX Testing</h1>
        <p className="mt-2 max-w-2xl text-lg">
          Find where real users would struggle. Give it a website, approve the tests and see the evidence.
        </p>
      </motion.div>

      <ol className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="How it works">
        {STEPS.map(([title, text], i) => (
          <motion.li key={title} {...rise(0.1 + i * 0.07)} whileHover={{ y: -4 }}
            className="rounded-lg border border-hx-snow/25 bg-hx-black/55 p-3 backdrop-blur-sm">
            <span className="grid h-7 w-7 place-items-center rounded-full bg-hx-snow font-display text-sm font-medium text-hx-blue">{i + 1}</span>
            <p className="mt-2 font-display font-medium">{title}</p>
            <p className="mt-0.5 text-sm text-hx-line">{text}</p>
          </motion.li>
        ))}
      </ol>

      <motion.section {...rise(0.4)} aria-labelledby="personas-title">
        <h2 id="personas-title" className="text-xl !text-hx-snow">Tested from three points of view</h2>
        <ul className="mt-2 grid gap-3 md:grid-cols-3">
          {PERSONAS.map(([name, focus, finds]) => (
            <motion.li key={name} whileHover={{ y: -4 }}
              className="rounded-lg border-t-4 border-hx-electric bg-hx-black/60 p-3 backdrop-blur-sm">
              <p className="font-display text-xs font-medium text-hx-electric">{focus}</p>
              <p className="font-display font-medium leading-snug">{name}</p>
              <p className="mt-1 text-sm text-hx-line">Looks for: {finds.charAt(0).toLowerCase() + finds.slice(1)}.</p>
            </motion.li>
          ))}
        </ul>
      </motion.section>
    </div>
  );
}
