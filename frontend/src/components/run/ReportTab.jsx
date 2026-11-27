/** The completed run as a readable report: summary, tests and problems, printable as a PDF with all three. */
import { useState } from 'react';
import { dateTime } from '../../lib/format';
import { summarise } from '../../lib/report';
import { Button, Card } from '../ui';
import { TabBar } from '../ui/Tabs3D';
import Overview from './report/Overview';
import Problems from './report/Problems';
import Tests from './report/Tests';

export default function ReportTab({ run }) {
  const [part, setPart] = useState('summary');
  const data = summarise(run);
  const engine = run.engine === 'live' ? `Personas used the AI model ${run.model}.`
    : run.engine === 'mixed' ? `Some tests used AI (${run.model}); others used fixed rules.`
      : 'Personas were simulated by fixed rules (no AI).';
  const sections = [
    ['summary', 'Summary', undefined, <Overview key="s" run={run} data={data} onShow={setPart} />],
    ['tests', 'Test results', data.tests.length, <Tests key="t" data={data} />],
    ['problems', 'Problems and fixes', data.findings.length, <Problems key="p" run={run} data={data} />],
  ];

  return (
    <div className="print-area space-y-4">
      <Card className="card-edge flex flex-wrap items-center gap-4">
        <div className="mr-auto">
          <img src="/brand/hexaware-logo-blue.png" alt="Hexaware" className="mb-2 h-4 w-auto" />
          <h2 className="text-2xl">{run.project_name ? `UX testing report: ${run.project_name}` : 'UX testing report'}</h2>
          <p className="hint break-all">{run.url} · {dateTime(run.created_at)}</p>
          <p className="hint">{engine}{data.fallback > 0 && ` AI was unavailable for ${data.fallback} of ${data.total} executions, which fixed rules ran instead.`}</p>
        </div>
        <Button className="no-print" onClick={() => window.print()}>Print / save as PDF</Button>
      </Card>
      <div className="no-print flex">
        <TabBar label="Report sections" idPrefix="report" current={part} onChange={setPart}
          tabs={sections.map(([id, label, count]) => ({ id, label, count }))} />
      </div>
      {sections.map(([id, label, , content]) => (
        <section key={id} aria-label={label} className={part === id ? '' : 'hidden print:block'}>
          <h3 className="section-title mb-2 hidden print:block">{label}</h3>
          {content}
        </section>
      ))}
    </div>
  );
}
