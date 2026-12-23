import { useEffect, useRef, useId, type ReactNode } from 'react';

interface Props {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  danger?: boolean;
  busy?: boolean;
}
export default function ConfirmAction({ title, children, confirmLabel, onConfirm, onCancel, danger, busy }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current!;
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
    cancel.current?.focus();
    return () => {
      dialog.close?.();
    };
  }, []);
  return (
    <dialog
      className="confirm-action no-print"
      ref={ref}
      role="alertdialog"
      aria-labelledby={id}
      aria-describedby={id + '-description'}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onCancel();
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          e.preventDefault();
          if (!busy) onCancel();
        }
      }}
    >
      <h3 id={id}>{title}</h3>
      <div id={id + '-description'}>{children}</div>
      <div className="confirm-actions">
        <button type="button" ref={cancel} disabled={busy} onClick={onCancel}>
          Cancel
        </button>
        <button type="button" data-danger={!!danger} disabled={busy} onClick={onConfirm}>
          {busy ? 'Saving…' : confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
