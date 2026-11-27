/** The three test modes as tabs. Each mode can be run on its own, or all together. */
import { useEffect, useState } from 'react';
import { api } from '../../../api/client';
import { isActive } from '../../../lib/format';
import { Alert, Button, Loader } from '../../ui';
import { TabBar, TabPanel } from '../../ui/Tabs3D';
import ModePanel, { modeProgress } from './ModePanel';

export default function PersonaLanes({ run, events, follow, reload }) {
  const [personas, setPersonas] = useState([]);
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let alive = true;
    api.personas().then((list) => alive && setPersonas(list)).catch((err) => alive && setError(err.message));
    return () => { alive = false; };
  }, []);

  const locked = run.audit.length > 0;
  const working = isActive(run.status);
  const approved = run.test_cases.filter((t) => t.approved);
  const tests = approved.length ? approved : run.test_cases;

  const start = async (ids) => {
    const replacing = run.results.some((r) => ids.includes(r.persona_id));
    if (replacing && !window.confirm('Run again? The earlier results of the selected persona(s) will be replaced.')) return;
    setBusy(true);
    setError('');
    try {
      await api.execute(run.id, {
        test_case_ids: tests.map((t) => t.id), persona_ids: ids, keep_other_results: ids.length < personas.length,
      });
      await reload();
      follow();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const progress = personas.map((p) => ({ persona: p, ...modeProgress(run, events, p, tests) }));
  // until a tab is chosen, show a mode that is running
  const current = selected || progress.find((m) => m.state === 'Running')?.persona.id || personas[0]?.id;
  const persona = personas.find((p) => p.id === current);
  const tabs = progress.map((m) => ({ id: m.persona.id, label: m.persona.name, count: `${m.finished}/${m.ids.length}` }));

  return (
    <section className="space-y-3">
      <div className="panel flex flex-wrap items-center gap-3 px-4 py-2">
        <div className="mr-auto">
          <h3 className="section-title">Test execution by mode</h3>
          <p className="hint">Three modes, {tests.length} selected test case(s) each. Choose a tab to follow its tests and read why each passed or failed.</p>
        </div>
        <Button disabled={working || locked || busy || !tests.length || !personas.length}
          onClick={() => start(personas.map((p) => p.id))}>Run all personas</Button>
      </div>
      {locked && <Alert tone="warn">Findings were already reviewed, so personas cannot be run again in this run. Start a new test.</Alert>}
      {error && <Alert>{error}</Alert>}
      {!persona ? !error && <Loader block label="Loading test modes" /> : (
        <>
          <TabBar tabs={tabs} current={current} onChange={setSelected} label="Test modes" idPrefix="mode" stretch />
          <TabPanel current={current} idPrefix="mode">
            <ModePanel key={persona.id} run={run} events={events} persona={persona} tests={tests} working={working}
              locked={locked} busy={busy} onRun={start} />
          </TabPanel>
        </>
      )}
    </section>
  );
}
