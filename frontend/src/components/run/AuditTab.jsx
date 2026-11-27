import { dateTime, downloadJson, pretty } from '../../lib/format';
import { Button, Card, Empty } from '../ui';

export default function AuditTab({ run }) {
  if (!run.audit.length) return <Empty>No review history. Finding review is not part of this interface.</Empty>;
  return (
    <Card className="overflow-x-auto">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-medium font-display">Audit log ({run.audit.length})</h2>
        <Button variant="ghost" onClick={() => downloadJson(run.audit, `audit-${run.id}.json`)}>Export audit log (JSON)</Button>
      </div>
      <table className="w-full min-w-[44rem] text-left text-sm">
        <thead><tr>{['Time', 'Reviewer', 'Finding', 'Action', 'Change', 'Reason'].map((h) => <th scope="col" key={h} className="p-2">{h}</th>)}</tr></thead>
        <tbody>
          {run.audit.map((e, i) => (
            <tr key={i} className="border-t border-hx-line align-top">
              <td className="p-2">{dateTime(e.ts)}</td><td className="p-2">{e.actor}</td><td className="p-2">{e.finding_id}</td>
              <td className="p-2 font-medium">{e.action}</td><td className="p-2">{pretty(e.field)}: {e.before} changed to {e.after}</td><td className="p-2">{e.reason || '–'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
