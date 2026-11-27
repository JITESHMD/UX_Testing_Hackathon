/** A confirmation window for actions that cannot be undone. Escape and Cancel both keep everything. */
import { useEffect, useRef } from 'react';
import { Alert, Button, Loader } from '.';

export default function ConfirmDialog({ title, children, confirmLabel, busy, error, onConfirm, onCancel }) {
  const dialog = useRef(null);
  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);
  return (
    <dialog ref={dialog} aria-labelledby="confirm-title" onCancel={(e) => { e.preventDefault(); if (!busy) onCancel(); }}
      className="m-auto w-[min(30rem,94vw)] rounded-lg bg-hx-snow p-6 text-hx-black backdrop:bg-hx-black/70">
      <h2 id="confirm-title" className="text-2xl">{title}</h2>
      <div className="mt-2 space-y-2 text-sm">{children}</div>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
      <div className="mt-5 flex items-center justify-end gap-3">
        {busy ? <Loader label="Deleting" /> : (
          <>
            {/* Cancel is focused first, so pressing Enter by accident deletes nothing */}
            <Button variant="ghost" autoFocus onClick={onCancel}>Cancel</Button>
            <Button className="!border-hx-error !bg-hx-error hover:!bg-hx-error hover:brightness-90" onClick={onConfirm}>{confirmLabel}</Button>
          </>
        )}
      </div>
    </dialog>
  );
}
