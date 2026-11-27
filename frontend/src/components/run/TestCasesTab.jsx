import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { isActive, pretty, shortName } from '../../lib/format';
import { Alert, Badge, Button, Card } from '../ui';

const INPUT = { mouse: 'Mouse', keyboard: 'Keyboard only', mixed: 'Keyboard first, then mouse' };
const KINDS = ['url_contains', 'text_visible', 'text_absent', 'element_visible', 'error_shown'];

function Editor({ draft, hasLogin, onSave, onCancel }) {
  const [value, setValue] = useState(draft);
  const set = (key, v) => setValue((d) => ({ ...d, [key]: v }));
  const setCheck = (i, patch) => set('assertions', value.assertions.map((a, n) => (n === i ? { ...a, ...patch } : a)));
  const id = (name) => `${draft.id}-${name}`;
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); onSave({ ...value, steps: value.steps.map((s) => s.trim()).filter(Boolean) }); }}>
      <div><label className="label" htmlFor={id('title')}>Title</label>
        <input id={id('title')} className="input" required minLength={3} maxLength={200} value={value.title} onChange={(e) => set('title', e.target.value)} /></div>
      <div><label className="label" htmlFor={id('objective')}>Objective (what the persona tries to do)</label>
        <textarea id={id('objective')} className="input" required minLength={3} maxLength={800} rows={2} value={value.objective} onChange={(e) => set('objective', e.target.value)} /></div>
      <div><label className="label" htmlFor={id('url')}>Start URL</label>
        <input id={id('url')} className="input" type="url" required value={value.start_url} onChange={(e) => set('start_url', e.target.value)} /></div>
      <div><label className="label" htmlFor={id('steps')}>Suggested steps (one per line)</label>
        <textarea id={id('steps')} className="input" rows={4} value={value.steps.join('\n')} onChange={(e) => set('steps', e.target.value.split('\n'))} /></div>
      {hasLogin && (
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={value.requires_login} onChange={(e) => set('requires_login', e.target.checked)} />
          Sign in to the website before this test
        </label>
      )}
      <fieldset className="space-y-2">
        <legend className="label">Pass checks (verified by code)</legend>
        {value.assertions.map((a, i) => (
          <div key={i} className="flex flex-wrap gap-2">
            <select aria-label={`Check ${i + 1} type`} className="input !w-44" value={a.kind} onChange={(e) => setCheck(i, { kind: e.target.value })}>
              {KINDS.map((k) => <option key={k} value={k}>{pretty(k)}</option>)}
            </select>
            <input aria-label={`Check ${i + 1} value`} className="input !w-auto flex-1" maxLength={300} disabled={a.kind === 'error_shown'}
              required={a.kind !== 'error_shown'} value={a.value} onChange={(e) => setCheck(i, { value: e.target.value })} />
            <Button variant="ghost" onClick={() => set('assertions', value.assertions.filter((_, n) => n !== i))}>Remove</Button>
          </div>
        ))}
        <Button variant="ghost" onClick={() => set('assertions', [...value.assertions, { kind: 'text_visible', value: '' }])}>+ Add check</Button>
      </fieldset>
      <div className="flex gap-2"><Button type="submit">Save test case</Button><Button variant="ghost" onClick={onCancel}>Cancel</Button></div>
    </form>
  );
}

export default function TestCasesTab({ run, reload, follow, openTab }) {
  const readOnly = isActive(run.status) || run.audit.length > 0;
  const [selected, setSelected] = useState(() => new Set(run.test_cases.map((c) => c.id)));
  const [personas, setPersonas] = useState([]);
  const [chosen, setChosen] = useState(new Set());
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.personas().then((list) => {
      setPersonas(list);
      // Older runs may list a persona that no longer exists, so keep only current ones.
      const previous = run.persona_ids.filter((id) => list.some((p) => p.id === id));
      setChosen(new Set(previous.length === run.persona_ids.length && previous.length ? previous : list.map((p) => p.id)));
    }).catch((e) => setError(e.message));
  }, [run.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = (set, update, id) => {
    const next = new Set(set);
    if (!next.delete(id)) next.add(id);
    update(next);
  };
  const guard = async (work) => {
    setBusy(true);
    setError('');
    try {
      await work();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  };
  const persist = (cases) => guard(async () => { await api.saveTestCases(run.id, cases); await reload(); });
  const save = async (next) => {
    if (await persist(run.test_cases.map((c) => (c.id === next.id ? next : c)))) setEditing(null);
  };
  const addCase = () => {
    const number = Math.max(0, ...run.test_cases.map((c) => Number(c.id.split('-')[1]) || 0)) + 1;
    const id = `TC-${String(number).padStart(3, '0')}`;
    persist([...run.test_cases, {
      id, title: 'New test case', type: 'journey', priority: 'medium', start_url: run.url,
      objective: 'Describe what the user wants to do', steps: [], script: [], assertions: [], requires_login: run.has_site_login, approved: false,
    }]).then((ok) => { if (ok) { setSelected((s) => new Set(s).add(id)); setEditing(id); } });
  };
  const start = () => guard(async () => {
    await api.execute(run.id, {
      test_case_ids: run.test_cases.filter((c) => selected.has(c.id)).map((c) => c.id),
      persona_ids: [...chosen],
    });
    follow();
    openTab('progress');
  });
  const count = run.test_cases.filter((c) => selected.has(c.id)).length;

  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {!readOnly && (
        <Card className="space-y-3">
          <h2 className="font-medium font-display">Review and approve</h2>
          <p className="text-sm text-hx-slate">Check each test and its pass checks, choose the personas, then run. Nothing runs until you approve.</p>
          <fieldset className="grid gap-2 md:grid-cols-3">
            <legend className="label">Personas</legend>
            {personas.map((p) => (
              <label key={p.id} className={`flex cursor-pointer gap-2 rounded-md p-3 ring-1 ${chosen.has(p.id) ? 'bg-hx-light ring-hx-blue' : 'ring-hx-line'}`}>
                <input type="checkbox" className="mt-1" checked={chosen.has(p.id)} onChange={() => toggle(chosen, setChosen, p.id)} />
                <span>
                  <span className="block font-display font-medium text-hx-dark">{p.name}</span>
                  <span className="my-1 block"><Badge>Focus: {p.focus}</Badge></span>
                  <span className="block text-xs text-hx-slate">{p.summary}</span>
                  <span className="mt-1 block text-xs text-hx-slate">Finds: {p.detects.join(', ')}</span>
                  <span className="mt-1 block text-xs text-hx-slate">
                    {INPUT[p.input_mode]} · {Math.round(p.zoom * 100)}% zoom · gives up after {p.patience} failed attempts
                  </span>
                </span>
              </label>
            ))}
          </fieldset>
          <div className="flex flex-wrap gap-2">
            <Button onClick={start} disabled={busy || !count || !chosen.size}>
              Approve and run {count} test(s) × {chosen.size} persona(s)
            </Button>
            <Button variant="ghost" onClick={addCase} disabled={busy}>+ New test case</Button>
          </div>
        </Card>
      )}
      <ul className="space-y-3">
        {run.test_cases.map((c) => (
          <li key={c.id}>
            <Card>
              {editing === c.id ? <Editor draft={c} hasLogin={run.has_site_login} onSave={save} onCancel={() => setEditing(null)} /> : (
                <div className="flex gap-3">
                  {!readOnly && <input type="checkbox" className="mt-1.5 h-4 w-4" aria-label={`Include ${c.id}`} checked={selected.has(c.id)} onChange={() => toggle(selected, setSelected, c.id)} />}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="mr-auto font-medium font-display">{c.id} · {c.title}</h3>
                      <Badge>{pretty(c.type)}</Badge><Badge>{c.priority} priority</Badge>
                      {run.has_site_login && <Badge>{c.requires_login ? 'signs in first' : 'signed out'}</Badge>}
                      {readOnly && c.approved && <Badge tone="pass">approved</Badge>}
                      {!readOnly && <Button variant="ghost" className="!px-3 !py-1" onClick={() => setEditing(c.id)}>Edit</Button>}
                    </div>
                    <p className="mt-1 text-sm text-hx-slate">{c.objective}</p>
                    {c.steps.length > 0 && <ol className="mt-2 list-decimal pl-5 text-sm text-hx-slate">{c.steps.map((s) => <li key={s}>{s}</li>)}</ol>}
                    <p className="mt-2 text-xs text-hx-slate">
                      Pass when: {c.assertions.map((a) => `${pretty(a.kind)} ${a.value}`).join(' AND ') || 'no checks (will be Blocked)'}
                    </p>
                  </div>
                </div>
              )}
            </Card>
          </li>
        ))}
      </ul>
      {run.persona_ids.length > 0 && readOnly && <p className="text-xs text-hx-slate">Personas used: {run.persona_ids.map((id) => shortName(personas.find((p) => p.id === id)?.name || id)).join(', ')}</p>}
    </div>
  );
}
