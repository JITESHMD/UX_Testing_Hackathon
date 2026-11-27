/** A glance at the newest screen and log lines on the Status section, with links to the full sections. */
import { Button, Shot } from '../../ui';

export default function LatestPeek({ runId, screen, events, onOpen }) {
  return (
    <div className="short-hide grid min-h-0 flex-1 gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="panel flex min-h-64 flex-col gap-2 p-3 lg:min-h-0">
        <div className="flex items-center justify-between gap-2">
          <h3 className="section-title">Latest screen</h3>
          <button type="button" className="link text-sm" onClick={() => onOpen('screens')}>All screens</button>
        </div>
        <div className="relative min-h-0 flex-1">
          <Shot runId={runId} path={screen?.screenshot} alt={screen?.title || 'Latest screen'} className="!absolute inset-0 h-full" />
        </div>
      </section>
      <section className="panel flex min-h-32 flex-col gap-2 overflow-hidden p-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="section-title">Latest activity</h3>
          <Button variant="ghost" className="!px-3 !py-1" onClick={() => onOpen('activity')}>Full activity</Button>
        </div>
        <ul className="flex min-h-0 flex-1 flex-col justify-end gap-1 overflow-hidden text-sm">
          {events.slice(-4).map((e) => (
            <li key={e.seq} className="shrink-0 truncate border-b border-hx-line pb-1" title={e.message}>
              <span className="mr-2 text-xs text-hx-slate">{new Date(e.ts).toLocaleTimeString()}</span>{e.message}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
