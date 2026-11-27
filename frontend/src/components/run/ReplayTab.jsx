import { motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { pretty, seconds, shortName } from '../../lib/format';
import { Badge, Button, Card, Shot } from '../ui';

export default function ReplayTab({ run, selection }) {
  const first = run.results.find((r) => r.verdict !== 'pass') || run.results[0];
  const [personaId, setPersona] = useState(selection?.personaId || first.persona_id);
  const [testId, setTest] = useState(selection?.testId || first.test_case_id);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);

  const personas = [...new Map(run.results.map((r) => [r.persona_id, r.persona_name]))];
  const mine = run.results.filter((r) => r.persona_id === personaId);
  const result = mine.find((r) => r.test_case_id === testId) || mine[0];
  const steps = result?.steps || [];
  const step = steps[Math.min(index, steps.length - 1)];

  useEffect(() => { setIndex(0); setPlaying(false); }, [personaId, testId]);
  useEffect(() => {
    if (!playing) return undefined;
    if (index >= steps.length - 1) { setPlaying(false); return undefined; }
    const timer = setTimeout(() => setIndex((i) => i + 1), 1800);
    return () => clearTimeout(timer);
  }, [playing, index, steps.length]);

  const keys = (e) => {
    if (e.key === 'ArrowRight') setIndex((i) => Math.min(i + 1, steps.length - 1));
    if (e.key === 'ArrowLeft') setIndex((i) => Math.max(i - 1, 0));
  };

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-end gap-4">
        <div role="group" aria-label="Persona" className="flex flex-wrap gap-2">
          {personas.map(([id, name]) => (
            <Button key={id} variant={id === personaId ? 'primary' : 'ghost'} aria-pressed={id === personaId} onClick={() => setPersona(id)}>{shortName(name)}</Button>
          ))}
        </div>
        <div className="min-w-60 flex-1">
          <label className="label" htmlFor="replay-test">Test case</label>
          <select id="replay-test" className="input" value={result?.test_case_id} onChange={(e) => setTest(e.target.value)}>
            {mine.map((r) => <option key={r.test_case_id} value={r.test_case_id}>{r.test_case_id} · {r.verdict.toUpperCase()} · {r.test_title}</option>)}
          </select>
        </div>
      </Card>
      {result && <p className="flex flex-wrap items-center gap-2 text-sm"><Badge tone={result.verdict} /> {result.reason}</p>}
      {!step ? <Card>No steps were recorded for this attempt.</Card> : (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]" onKeyDown={keys}>
          <Card>
            <motion.div key={`${personaId}-${testId}-${step.step}`} initial={{ opacity: 0.4 }}
              animate={{ opacity: 1 }}>
              <Shot runId={run.id} path={step.screenshot} alt={`Step ${step.step} on ${step.path}`} className="h-56 bg-hx-light sm:h-[26rem]" />
            </motion.div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button variant="ghost" onClick={() => setIndex(Math.max(index - 1, 0))} disabled={index === 0}>Previous</Button>
              <Button onClick={() => { if (index >= steps.length - 1) setIndex(0); setPlaying((p) => !p); }}>{playing ? 'Pause' : 'Play'}</Button>
              <Button variant="ghost" onClick={() => setIndex(Math.min(index + 1, steps.length - 1))} disabled={index >= steps.length - 1}>Next</Button>
              <input type="range" className="flex-1" min={0} max={steps.length - 1} value={Math.min(index, steps.length - 1)}
                onChange={(e) => setIndex(Number(e.target.value))} aria-label="Step" aria-valuetext={`Step ${step.step} of ${steps.length}`} />
              <span className="text-sm tabular-nums">{step.step}/{steps.length}</span>
            </div>
            <ol className="mt-3 flex gap-2 overflow-x-auto pb-2" aria-label="All steps">
              {steps.map((s, i) => (
                <li key={s.step}>
                  <button type="button" onClick={() => setIndex(i)} aria-current={i === index ? 'step' : undefined}
                    className={`w-24 rounded-lg p-1 text-left text-xs ring-1 ${i === index ? 'bg-hx-light ring-hx-blue' : 'ring-hx-line'}`}>
                    <img src={api.shotUrl(run.id, s.screenshot)} alt="" loading="lazy" className="h-14 w-full rounded object-cover object-top" />
                    {s.step}. {pretty(s.action)}{s.friction.length ? ' (friction)' : ''}
                  </button>
                </li>
              ))}
            </ol>
          </Card>
          <Card className="space-y-4" aria-live="polite">
            <blockquote className="rounded-md rounded-bl-sm bg-hx-light p-4 text-base ring-1 ring-hx-blue">“{step.observation}”</blockquote>
            <div>
              <p className="label">Confusion {step.confusion}/5</p>
              <div className="flex gap-1" aria-hidden="true">
                {[1, 2, 3, 4, 5].map((n) => <span key={n} className={`h-2 flex-1 rounded ${n <= step.confusion ? (step.confusion >= 4 ? 'bg-hx-error' : 'bg-hx-blue') : 'bg-hx-light'}`} />)}
              </div>
            </div>
            <dl className="space-y-2 text-sm">
              <div><dt className="label">Action</dt><dd>{pretty(step.action)} {step.target && <strong>“{step.target}”</strong>} {step.value && <code>{step.value}</code>}</dd></div>
              <div><dt className="label">Result</dt><dd className="capitalize">{pretty(step.result)}</dd></div>
              <div><dt className="label">Page</dt><dd className="break-all">{step.path}</dd></div>
              <div><dt className="label">Estimated time on screen</dt><dd>{seconds(step.dwell_ms)}</dd></div>
              <div><dt className="label">Friction</dt><dd className="flex flex-wrap gap-1">{step.friction.length ? step.friction.map((f) => <Badge key={f} tone="medium">{pretty(f)}</Badge>) : 'none'}</dd></div>
              <div><dt className="label">Accessibility rules failing on this page</dt><dd className="flex flex-wrap gap-1">{step.a11y_violations.length ? step.a11y_violations.map((f) => <Badge key={f} tone="high">{f}</Badge>) : 'none'}</dd></div>
            </dl>
          </Card>
        </div>
      )}
    </div>
  );
}
