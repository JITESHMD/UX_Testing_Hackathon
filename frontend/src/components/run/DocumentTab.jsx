import { useState } from 'react';
import { api } from '../../api/client';
import { download } from '../../lib/format';
import { Alert, Badge, Button, Card, Loader, Shot } from '../ui';

const FunctionTable = ({ rows }) => (
  <div className="overflow-x-auto">
    <table className="data-table min-w-[32rem]">
      <thead><tr><th scope="col" className="w-1/4">Control</th><th scope="col">Observed behaviour</th></tr></thead>
      <tbody>{rows.map((f, i) => <tr key={`${f.control}-${i}`}><td>{f.control}</td><td>{f.behaviour}</td></tr>)}</tbody>
    </table>
  </div>
);

export default function DocumentTab({ run }) {
  const doc = run.document;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const pdf = async () => {
    setBusy(true);
    setError('');
    try {
      download(await api.report(run.id, 'functionality.pdf'), `functionality-${run.id}.pdf`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center gap-4">
        <div className="mr-auto max-w-3xl">
          <h2 className="text-2xl">Functionality document: {doc.title}</h2>
          <p className="mt-1">{doc.overview}</p>
          <p className="hint mt-1">{doc.access}</p>
        </div>
        {busy ? <Loader label="Creating PDF" /> : <Button onClick={pdf}>Download PDF</Button>}
        <Button variant="ghost" onClick={() => download(new Blob([doc.markdown], { type: 'text/markdown' }), `functionality-${run.id}.md`)}>Download Markdown</Button>
      </Card>
      {error && <Alert>{error}</Alert>}
      <Card>
        <h3 className="section-title mb-2">User flows</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm">{doc.flows.map((flow) => <li key={flow}>{flow}</li>)}</ul>
      </Card>
      {doc.common_functions?.length > 0 && (
        <Card><h3 className="section-title mb-2">Common navigation and controls</h3><FunctionTable rows={doc.common_functions} /></Card>
      )}
      {doc.pages.map((page) => (
        <Card key={page.page_id} className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="section-title mr-auto">{page.page_id} · {page.title}</h3>
            <Badge>{page.requires_login ? 'Signed in' : 'Public'}</Badge>
            <Badge>{page.a11y_count} accessibility rule(s) failed</Badge>
          </div>
          <p className="hint break-all">{page.path} · {page.reached_by}</p>
          <p>{page.purpose}</p>
          <div className="grid gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
            <Shot runId={run.id} path={page.screenshot} alt={`Screen ${page.title}`} className="h-52" />
            <div className="space-y-3">
              {page.functions.length ? <FunctionTable rows={page.functions} /> : <p className="hint">Only the common controls appear on this screen.</p>}
              {page.forms.length > 0 && <p className="text-sm"><strong>Input fields: </strong>{page.forms.join(', ')}</p>}
              {page.validations.map((v) => <p key={v} className="text-sm"><strong>Validation: </strong>{v}</p>)}
            </div>
          </div>
        </Card>
      ))}
      <Card>
        <h3 className="section-title mb-2">Not covered and limitations</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm">{doc.limitations.map((note) => <li key={note}>{note}</li>)}</ul>
      </Card>
    </div>
  );
}
