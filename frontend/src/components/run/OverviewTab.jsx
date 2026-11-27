/** Results: a card per test case; opening one shows each persona's decision, final screen and steps. */
import { useState } from 'react';
import { SEVERITIES } from '../../lib/format';
import { Button, Empty, Stat } from '../ui';
import TestCaseCard from './results/TestCaseCard';
import TestCaseDetail from './results/TestCaseDetail';

const unique = (list, key) => [...new Map(list.map((i) => [i[key], i])).values()];

const CATEGORIES = [
  ['all', 'All test cases', () => true],
  ['pass', 'Passed by all', (results) => results.every((r) => r.verdict === 'pass')],
  ['fail', 'With a failure', (results) => results.some((r) => r.verdict === 'fail')],
  ['blocked', 'Blocked', (results) => results.some((r) => r.verdict === 'blocked')],
];

export default function OverviewTab({ run, openReplay }) {
  const [openId, setOpenId] = useState(null);
  const [category, setCategory] = useState('all');

  const personas = unique(run.results, 'persona_id').map((r) => ({ id: r.persona_id, name: r.persona_name }));
  const tests = unique(run.results, 'test_case_id').map((r) => ({
    id: r.test_case_id,
    title: r.test_title,
    definition: run.test_cases.find((c) => c.id === r.test_case_id),
    results: run.results.filter((x) => x.test_case_id === r.test_case_id),
  }));
  const count = (verdict) => run.results.filter((r) => r.verdict === verdict).length;
  const journeyIds = new Set(run.test_cases.filter((c) => c.type === 'journey').map((c) => c.id));
  const journeys = run.results.filter((r) => journeyIds.has(r.test_case_id));

  const position = tests.findIndex((t) => t.id === openId);
  if (position >= 0) {
    return (
      <TestCaseDetail run={run} test={tests[position]} personas={personas} openReplay={openReplay}
        onBack={() => setOpenId(null)}
        onPrevious={position > 0 ? () => setOpenId(tests[position - 1].id) : null}
        onNext={position < tests.length - 1 ? () => setOpenId(tests[position + 1].id) : null} />
    );
  }

  const active = category === 'blocked' && !count('blocked') ? 'all' : category;
  const matches = CATEGORIES.find(([id]) => id === active)[2];
  const shown = tests.filter((t) => matches(t.results));

  return (
    <div className="space-y-4">
      <div className={`grid gap-3 sm:grid-cols-2 ${count('blocked') ? 'lg:grid-cols-5' : 'lg:grid-cols-4'}`}>
        <Stat label="Passed" value={count('pass')} hint={`of ${run.results.length} executions`} />
        <Stat label="Failed" value={count('fail')} />
        {count('blocked') > 0 && <Stat label="Blocked" value={count('blocked')} hint="Could not be judged" />}
        <Stat label="Journeys completed" value={journeys.length ? `${journeys.filter((r) => r.verdict === 'pass').length}/${journeys.length}` : '–'} />
        <Stat label="Findings" value={run.status === 'completed' ? run.findings.length : '…'}
          hint={SEVERITIES.map((s) => `${run.findings.filter((f) => f.severity === s).length} ${s}`).join(' · ')} />
      </div>

      <div role="group" aria-label="Show test cases by result" className="flex flex-wrap items-center gap-2">
        {CATEGORIES.filter(([id]) => id !== 'blocked' || count('blocked') > 0).map(([id, label, test]) => (
          <Button key={id} variant={active === id ? 'primary' : 'ghost'} aria-pressed={active === id} onClick={() => setCategory(id)}>
            {label} ({tests.filter((t) => test(t.results)).length})
          </Button>
        ))}
        <p className="hint ml-auto">Select a test case to see its steps, final screens and decisions.</p>
      </div>

      {!shown.length && <Empty>No test cases in this category.</Empty>}
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {shown.map((test, i) => (
          <TestCaseCard key={test.id} test={test} personas={personas} index={i} onOpen={() => setOpenId(test.id)} />
        ))}
      </ul>
    </div>
  );
}
