import { shortName } from '../../../lib/format';
import { Badge, Shot } from '../../ui';

export default function Problems({ run, data }) {
  const name = (id) => shortName(data.personas.find((p) => p.id === id)?.name || id);
  if (!data.findings.length) return <p className="panel p-4">No friction or accessibility problems were found.</p>;
  return (
    <ul className="grid gap-3 lg:grid-cols-2">
      {data.findings.map((f) => (
        <li key={f.id}>
          <article className="panel card-edge flex h-full flex-col gap-2 p-4">
            <p className="flex flex-wrap items-center gap-2"><Badge tone={f.severity} /><span className="hint">{f.id} · {f.category}</span></p>
            <h4 className="font-display font-medium text-hx-dark">{f.title}</h4>
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_9rem]">
              <p className="text-sm break-words">{f.description}</p>
              <Shot runId={run.id} path={f.evidence.find((e) => e.screenshot)?.screenshot} alt={`Evidence for ${f.title}`} className="h-24" />
            </div>
            <p className="rounded-md bg-hx-light p-2 text-sm"><strong>What to do: </strong>{f.suggested_fix}</p>
            <p className="hint mt-auto break-words">
              Affects: {f.personas.length ? f.personas.map(name).join(', ') : 'found by the site scan'} · Page: {f.path || 'whole journey'}
              {f.wcag ? ` · WCAG level ${f.wcag}` : ''} · Score {f.score}
            </p>
          </article>
        </li>
      ))}
    </ul>
  );
}
