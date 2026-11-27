import { AnimatePresence, motion } from 'framer-motion';
import { useState } from 'react';
import { pretty, SEVERITIES, shortName } from '../../lib/format';
import { Badge, Card, Empty, Shot } from '../ui';

function Details(props) {
  const { finding, run, openReplay } = props;
  const b = finding.breakdown;
  return (
    <div className="space-y-3 pt-3">
      <p className="text-sm text-hx-slate">{finding.description}</p>
      <p className="rounded-md border-l-4 border-hx-blue bg-hx-light p-3 text-sm"><strong>Suggested fix: </strong>{finding.suggested_fix}</p>
      <p className="text-xs text-hx-slate">
        Score {finding.score} = personas {b.personas} + journey blocking {b.blocking} + WCAG {b.wcag} + confusion {b.confusion}
        {' '}· found by {finding.source}{finding.wcag ? ` · WCAG level ${finding.wcag}` : ''}{finding.path ? ` · ${finding.path}` : ''}
      </p>
      <h4 className="label">Evidence</h4>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {finding.evidence.map((e, i) => (
          <li key={i} className="rounded-md bg-hx-light p-2 text-xs">
            <Shot runId={run.id} path={e.screenshot} alt={`Evidence for ${finding.title}`} className="h-28 bg-hx-light" />
            <p className="mt-1 font-medium">{e.persona ? `${shortName(run.results.find((r) => r.persona_id === e.persona)?.persona_name || e.persona)} · ${e.test_case_id} step ${e.step}` : 'Site scan'}</p>
            <p className="line-clamp-3 text-hx-slate">{e.note}</p>
            {e.persona && <button type="button" className="mt-1 underline" onClick={() => openReplay({ testId: e.test_case_id, personaId: e.persona })}>Open replay</button>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function FindingsTab(props) {
  const { run } = props;
  const [severity, setSeverity] = useState('all');
  const [open, setOpen] = useState(run.findings[0]?.id);
  const shown = run.findings.filter((f) => severity === 'all' || f.severity === severity);
  if (!run.findings.length) return <Empty>No friction or accessibility findings in this run.</Empty>;
  return (
    <div className="space-y-3">
      <Card className="flex flex-wrap items-end gap-3">
        <div><label className="label" htmlFor="f-severity">Severity</label><select id="f-severity" className="input" value={severity} onChange={(e) => setSeverity(e.target.value)}>{['all', ...SEVERITIES].map((s) => <option key={s}>{s}</option>)}</select></div>
        <p className="ml-auto text-sm text-hx-slate">{shown.length} of {run.findings.length} finding(s)</p>
      </Card>
      {!shown.length && <Empty>No findings match these filters.</Empty>}
      <ul className="space-y-3">
        {shown.map((f) => (
          <li key={f.id}>
            <Card>
              <button type="button" className="flex w-full flex-wrap items-center gap-2 text-left" aria-expanded={open === f.id} onClick={() => setOpen(open === f.id ? null : f.id)}>
                <Badge tone={f.severity} />
                <span className="mr-auto font-medium font-display">{f.id} · {f.title}</span>
                <Badge>{pretty(f.category)}</Badge>
                <span className="text-xs text-hx-slate">{f.personas.length ? `${f.personas.length} persona(s)` : 'scan only'} · score {f.score} · confidence {Math.round(f.confidence * 100)}%</span>
                <span aria-hidden="true" className="link text-sm">{open === f.id ? 'Hide' : 'Details'}</span>
              </button>
              <AnimatePresence initial={false}>
                {open === f.id && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                    <Details {...props} finding={f} />
                  </motion.div>
                )}
              </AnimatePresence>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}
