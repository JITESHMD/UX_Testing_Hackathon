import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { pretty } from '../../lib/format';

/* Status is always written as text; colour only supports it. */
const TONES = {
  pass: 'border-hx-blue bg-hx-blue text-hx-snow',
  fail: 'border-hx-error bg-hx-error text-hx-snow',
  blocked: 'border-hx-honey bg-hx-canary text-hx-black',
  critical: 'border-hx-error bg-hx-error text-hx-snow',
  high: 'border-hx-honey bg-hx-honey text-hx-black',
  medium: 'border-hx-canary bg-hx-canary text-hx-black',
  low: 'border-hx-line bg-hx-light text-hx-black',
  accepted: 'border-hx-blue bg-hx-snow text-hx-blue',
  edited: 'border-hx-dark bg-hx-snow text-hx-dark',
  dismissed: 'border-hx-silver bg-hx-light text-hx-slate',
  neutral: 'border-hx-line bg-hx-snow text-hx-dark',
};

export function Badge({ tone = 'neutral', children }) {
  return (
    <span className={`inline-block rounded border px-2 py-0.5 font-display text-xs font-medium capitalize ${TONES[tone] || TONES.neutral}`}>
      {children ?? pretty(tone)}
    </span>
  );
}

const BUTTONS = {
  primary: 'border-hx-blue bg-hx-blue text-hx-snow hover:bg-hx-dark hover:border-hx-dark',
  ghost: 'border-hx-line bg-hx-snow text-hx-dark hover:border-hx-blue',
  danger: 'border-hx-error bg-hx-snow text-hx-error hover:bg-hx-light',
};

export function Button({ variant = 'primary', className = '', ...props }) {
  return (
    <button type="button" {...props}
      className={`press-3d rounded-md border px-4 py-2 font-display text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${BUTTONS[variant]} ${className}`} />
  );
}

export function Card({ className = '', children, ...props }) {
  return <div className={`panel p-5 ${className}`} {...props}>{children}</div>;
}

export function Alert({ tone = 'error', children }) {
  const style = tone === 'error' ? 'border-hx-error' : 'border-hx-honey';
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`rounded-md border border-l-4 bg-hx-snow px-4 py-3 text-sm ${style}`}>
      {children}
    </div>
  );
}

export function Stat({ label, value, hint }) {
  return (
    <Card>
      <p className="font-display text-xs font-medium text-hx-slate">{label}</p>
      <p className="mt-1 font-display text-4xl font-light text-hx-blue">{value}</p>
      {hint && <p className="hint mt-1">{hint}</p>}
    </Card>
  );
}

export function Loader({ label = 'Loading', block = false }) {
  return (
    <div role="status" className={block ? 'grid min-h-64 place-items-center' : 'inline-flex items-center gap-3'}>
      <div className="flex flex-col items-center gap-3">
        <span className="cube-scene" aria-hidden="true">
          <span className="cube"><span /><span /><span /><span /><span /><span /></span>
        </span>
        <span className="hint">{label}</span>
      </div>
    </div>
  );
}

/** Screenshot thumbnail that opens full size in a native dialog. */
export function Shot({ runId, path, alt, className = '' }) {
  const [open, setOpen] = useState(false);
  const [broken, setBroken] = useState(false);
  useEffect(() => setBroken(false), [path]);
  if (!path || broken) {
    return <div className={`grid min-h-24 place-items-center rounded-md bg-hx-light text-xs text-hx-slate ${className}`}>No screenshot</div>;
  }
  const src = api.shotUrl(runId, path);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-label={`Enlarge screenshot: ${alt}`}
        className={`block w-full overflow-hidden rounded-md border border-hx-line bg-hx-light ${className}`}>
        <img src={src} alt={alt} loading="lazy" onError={() => setBroken(true)} className="mx-auto block h-full w-full object-contain" />
      </button>
      {open && (
        <dialog ref={(node) => node && !node.open && node.showModal()} onClose={() => setOpen(false)} onClick={() => setOpen(false)}
          className="m-auto max-h-[92vh] max-w-[92vw] rounded-lg bg-hx-snow p-3 backdrop:bg-hx-black/80">
          <img src={src} alt={alt} className="max-h-[82vh] max-w-full" />
          <form method="dialog" className="mt-3 text-right"><Button variant="ghost" type="submit">Close</Button></form>
        </dialog>
      )}
    </>
  );
}

export const Empty = ({ children }) => <Card className="text-center text-sm text-hx-slate">{children}</Card>;
