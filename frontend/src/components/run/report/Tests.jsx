import { shortName } from '../../../lib/format';
import { plainReason } from '../../../lib/report';
import { Badge } from '../../ui';

export default function Tests({ data }) {
  return (
    <ul className="grid gap-3 lg:grid-cols-2">
      {data.tests.map((test) => (
        <li key={test.id} className="panel card-edge p-4">
          <h4 className="font-display font-medium text-hx-dark">{test.id} · {test.title}</h4>
          <p className="hint">{test.results.filter((r) => r.verdict === 'pass').length} of {test.results.length} passed</p>
          <ul className="mt-2 space-y-2">
            {test.results.map((r) => (
              <li key={r.persona_id} className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-3 border-t border-hx-line pt-2">
                <span><Badge tone={r.verdict} /></span>
                <span className="text-sm">
                  <strong>{shortName(r.persona_name)}</strong>
                  <span className="hint block break-words">{plainReason(r)}</span>
                </span>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}
