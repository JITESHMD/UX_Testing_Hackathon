import { Button } from '.';

/** Page buttons used instead of scrolling lists. Page 0 is the first page. */
export default function Pager({ page, pages, onChange, previous = 'Previous', next = 'Next' }) {
  if (pages <= 1) return null;
  return (
    <div className="flex shrink-0 items-center justify-end gap-2">
      <Button variant="ghost" className="!px-3 !py-1" disabled={page === 0} onClick={() => onChange(page - 1)}>{previous}</Button>
      <span className="hint tabular-nums">{page + 1} / {pages}</span>
      <Button variant="ghost" className="!px-3 !py-1" disabled={page >= pages - 1} onClick={() => onChange(page + 1)}>{next}</Button>
    </div>
  );
}
