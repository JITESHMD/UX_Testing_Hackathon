/** The first thing a reader needs: how it went, who struggled and what to fix first. */
import { motion } from 'framer-motion';
import { SEVERITIES } from '../../../lib/format';
import { plainReason } from '../../../lib/report';
import { Badge, Card, Shot } from '../../ui';

const TILE = { critical: 'border-t-hx-error', high: 'border-t-hx-honey', medium: 'border-t-hx-canary', low: 'border-t-hx-bright' };

const rise = (i) => ({ initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 }, transition: { delay: i * 0.05, duration: 0.28 } });

function Headline({ data }) {
  const verdict = data.urgent > 0 ? `${data.urgent} critical or high problem(s) need attention first.`
    : data.fail + data.blocked > 0 ? 'No critical or high problems, but some tests did not pass.'
      : 'All executed tests passed.';
  return (
    <Card className="card-edge grid items-center gap-5 md:grid-cols-[9rem_1fr]">
      <div className="mx-auto grid h-32 w-32 place-items-center rounded-full"
        style={{ background: `conic-gradient(var(--color-hx-blue) ${data.passRate}%, var(--color-hx-light) 0)` }}
        role="img" aria-label={`${data.passRate}% of test executions passed`}>
        <span className="grid h-24 w-24 place-items-center rounded-full bg-hx-snow">
          <span className="text-center">
            <span className="block font-display text-3xl font-light text-hx-blue">{data.passRate}%</span>
            <span className="text-xs text-hx-slate">passed</span>
          </span>
        </span>
      </div>
      <div>
        <h3 className="text-2xl !font-light">{verdict}</h3>
        <p className="mt-1">{data.total} test executions across {data.personas.length} persona(s) found {data.findings.length} problem(s).</p>
        <dl className="mt-3 grid grid-cols-3 gap-2">
          {[['Passed', data.pass, 'bg-hx-blue text-hx-snow'], ['Failed', data.fail, 'bg-hx-error text-hx-snow'], ['Blocked', data.blocked, 'bg-hx-canary text-hx-black']].map(([name, value, colour]) => (
            <div key={name} className={`rounded-md px-3 py-2 ${colour}`}>
              <dt className="text-xs">{name}</dt>
              <dd className="m-0 font-display text-2xl font-light">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Card>
  );
}

export default function Overview({ run, data, onShow }) {
  const first = data.findings.slice(0, 3);
  return (
    <div className="space-y-4">
      <Headline data={data} />

      <section>
        <h3 className="section-title mb-2">Problems by severity</h3>
        <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {SEVERITIES.map((level) => (
            <li key={level} className={`panel border-t-4 px-4 py-2 ${TILE[level]}`}>
              <p className="font-display text-xs font-medium capitalize text-hx-slate">{level}</p>
              <p className="font-display text-3xl font-light text-hx-dark">{data.severities[level]}</p>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3 className="section-title mb-2">How each persona did</h3>
        <ul className="grid gap-3 lg:grid-cols-3">
          {data.personas.map((p, i) => {
            const failed = p.results.filter((r) => r.verdict !== 'pass');
            return (
              <motion.li key={p.id} {...rise(i)} className="panel card-edge flex flex-col gap-2 p-4">
                <h4 className="font-display font-medium text-hx-dark">{p.name}</h4>
                <p className="text-sm"><span className="font-display text-2xl font-light text-hx-blue">{p.passed}/{p.total}</span> tests passed</p>
                <div className="h-2.5 rounded-full bg-hx-light"><div className="h-2.5 rounded-full bg-hx-blue" style={{ width: `${p.rate}%` }} /></div>
                {p.journeys.map((j) => (
                  <p key={j.test_case_id} className="flex items-start gap-2 text-sm"><Badge tone={j.verdict} /><span>Main journey ({j.test_case_id})</span></p>
                ))}
                <p className="text-sm">
                  <strong>{failed.length ? `First issue (${failed[0].test_case_id}): ` : 'No failed tests. '}</strong>
                  {failed.length ? plainReason(failed[0]) : ''}
                </p>
              </motion.li>
            );
          })}
        </ul>
      </section>

      <section>
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="section-title">Fix these first</h3>
          <button type="button" className="link text-sm" onClick={() => onShow('problems')}>All {data.findings.length} problems</button>
        </div>
        {!first.length && <Card>No friction or accessibility problems were found.</Card>}
        <ol className="grid gap-3 lg:grid-cols-3">
          {first.map((f, i) => (
            <motion.li key={f.id} {...rise(i)} className="panel card-edge flex flex-col gap-2 p-4">
              <p className="flex items-center gap-2"><span className="font-display text-xl font-light text-hx-blue">{i + 1}</span><Badge tone={f.severity} /></p>
              <h4 className="font-display font-medium text-hx-dark">{f.title}</h4>
              <Shot runId={run.id} path={f.evidence.find((e) => e.screenshot)?.screenshot} alt={`Evidence for ${f.title}`} className="h-32" />
              <p className="rounded-md bg-hx-light p-2 text-sm"><strong>What to do: </strong>{f.suggested_fix}</p>
            </motion.li>
          ))}
        </ol>
      </section>
    </div>
  );
}
