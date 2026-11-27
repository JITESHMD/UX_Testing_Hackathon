import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { ResultDonut, SeverityColumns } from '../components/dashboard/Charts';
import KeyFigures from '../components/dashboard/KeyFigures';
import Panel from '../components/dashboard/Panel';
import RecentRuns from '../components/dashboard/RecentRuns';
import Backdrop from '../components/three/Backdrop';
import { Alert, Loader } from '../components/ui';

export default function DashboardPage() {
  const [site, setSite] = useState('');
  const [stats, setStats] = useState(null);
  const [system, setSystem] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const [next, info] = await Promise.all([api.stats(site), api.system()]);
      setStats(next);
      setSystem(info);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [site]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 20000);
    return () => clearInterval(timer);
  }, [load]);

  if (!stats) return error ? <Alert>{error}</Alert> : <Loader block label="Loading dashboard" />;
  const t = stats.totals;

  return (
    <div className="space-y-5">
      <section className="relative overflow-hidden rounded-lg">
        <Backdrop />
        <div className="absolute inset-0 bg-hx-black/55" />
        <div className="relative flex flex-wrap items-center gap-x-4 gap-y-3 px-6 py-6 text-hx-snow">
          <div className="mr-auto min-w-0">
            <h1 className="text-3xl">Dashboard</h1>
            <p className="text-sm">
              {t.executions ? 'See how your websites work for different people, and what to improve first.'
                : 'Start a new test to see how your website works for different people.'}
            </p>
          </div>
          <Link to="/new" className="press-3d rounded-md bg-hx-snow px-4 py-2 font-display text-sm font-medium text-hx-blue">Start a new test</Link>
        </div>
      </section>

      {error && <Alert>{error}</Alert>}
      {system?.browser_problem && <Alert>{system.browser_problem}</Alert>}

      <div className="panel flex flex-wrap items-center gap-3 px-5 py-3">
        <label htmlFor="site-filter" className="font-display text-sm font-medium text-hx-dark">Website</label>
        <select id="site-filter" className="input !w-full !max-w-md !py-1.5" value={site} onChange={(e) => setSite(e.target.value)}>
          <option value="">All websites</option>
          {stats.sites.map((s) => <option key={s.site} value={s.site}>{s.site} ({s.runs} run(s))</option>)}
        </select>
        <p className="hint ml-auto">{site ? 'Figures below are for this website only.' : 'Figures below cover every tested website.'}</p>
      </div>

      <KeyFigures stats={stats} />

      <div className="grid items-stretch gap-5 lg:grid-cols-3">
        <Panel className="min-h-80" title="Test results" note={`${t.executions} executions · ${t.steps.toLocaleString()} steps`} delay={0.1}>
          <ResultDonut verdicts={stats.verdicts} total={t.executions} />
        </Panel>
        <Panel className="min-h-80" title="Problems by severity" note={`${t.findings} findings across all selected runs`} delay={0.15}>
          <SeverityColumns severities={stats.severities} />
        </Panel>
        <Panel className="min-h-[28rem]" title="Recent history" delay={0.2} action={<Link className="link text-sm" to="/history">Full history</Link>}>
          <RecentRuns runs={stats.recent} />
        </Panel>
      </div>

    </div>
  );
}
