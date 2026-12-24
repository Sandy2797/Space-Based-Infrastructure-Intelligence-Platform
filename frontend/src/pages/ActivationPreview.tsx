import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import logo from '../assets/Logo.webp';
import '../login.css';
import './activationPreview.css';

type Props = {
  person: { name: string; email: string; role: string };
  stage: 'pending' | 'expired' | 'success';
  onActivate: () => void;
  onClose: () => void;
  invitations?: boolean;
};

export function ActivationFields({
  onActivate,
  sample = true,
  busy = false,
}: {
  onActivate: (password: string, confirmation: string) => void;
  sample?: boolean;
  busy?: boolean;
}) {
  const [first, setFirst] = useState('');
  const [second, setSecond] = useState('');
  const [show, setShow] = useState(false);
  const [showAgain, setShowAgain] = useState(false);
  const longEnough = Array.from(first).length >= 16 && !!first.trim();
  const match = !!second && first === second;
  const ready = longEnough && match && !busy;
  const fill = () => {
    setFirst('Sample-Orbit-2026');
    setSecond('Sample-Orbit-2026');
  };
  return (
    <>
      <div className="act-line">
        <label htmlFor="act-first">Create password</label>
        {sample && (
          <button type="button" onClick={fill}>
            Fill sample
          </button>
        )}
      </div>
      <div className="orbit-field">
        <input
          id="act-first"
          type={show ? 'text' : 'password'}
          readOnly={busy}
          autoComplete={sample ? 'off' : 'new-password'}
          spellCheck={false}
          value={first}
          onChange={(e) => setFirst(e.target.value)}
          aria-describedby="act-length"
          placeholder={sample ? 'Test password only' : 'New password'}
        />
        <button
          type="button"
          className="orbit-eye"
          aria-label={show ? 'Hide password' : 'Show password'}
          onClick={() => setShow(!show)}
        >
          {show ? 'Hide' : 'Show'}
        </button>
      </div>
      <p id="act-length" aria-live="polite" className={longEnough ? 'act-ok' : ''}>
        {longEnough ? '✓ Length requirement met' : 'Use at least 16 characters.'}
      </p>
      <label htmlFor="act-second">Confirm password</label>
      <div className="orbit-field">
        <input
          id="act-second"
          type={showAgain ? 'text' : 'password'}
          readOnly={busy}
          autoComplete={sample ? 'off' : 'new-password'}
          spellCheck={false}
          value={second}
          onChange={(e) => setSecond(e.target.value)}
          aria-describedby="act-match"
          aria-invalid={!!second && !match}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && ready && !e.nativeEvent.isComposing) onActivate(first, second);
          }}
          placeholder={sample ? 'Repeat test password' : 'Repeat new password'}
        />
        <button
          type="button"
          className="orbit-eye"
          aria-label={showAgain ? 'Hide confirmation' : 'Show confirmation'}
          onClick={() => setShowAgain(!showAgain)}
        >
          {showAgain ? 'Hide' : 'Show'}
        </button>
      </div>
      <p id="act-match" aria-live="polite" className={match ? 'act-ok' : second ? 'act-error' : ''}>
        {match ? '✓ Passwords match' : second ? 'Passwords do not match.' : 'Both entries must match.'}
      </p>
      <button type="button" className="orbit-submit" disabled={!ready} onClick={() => onActivate(first, second)}>
        {busy ? 'Activating…' : sample ? 'Activate sample account' : 'Activate account'}
      </button>
    </>
  );
}

export default function ActivationPreview({ person, stage, onActivate, onClose, invitations }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    if (dialog.showModal) dialog.showModal();
    else dialog.setAttribute('open', '');
    return () => dialog.close?.();
  }, []);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    ref.current?.scrollTo?.(0, 0);
  }, [stage]);
  return createPortal(
    <dialog
      className="act-dialog"
      ref={ref}
      aria-labelledby="act-heading"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          e.preventDefault();
          onClose();
        }
      }}
    >
      <div className="orbit-login act-page">
        <section className="orbit-panel">
          <div className="orbit-mark">
            <img src={logo} alt="Space-Based Infrastructure Intelligence" />
          </div>
          <div className="act-kicker">Employee preview</div>
          <h1 id="act-heading" tabIndex={-1}>
            {stage === 'pending'
              ? 'Activate your account'
              : stage === 'expired'
                ? 'Invitation expired'
                : 'Sample account activated'}
          </h1>
          <dl>
            <dt>Full name</dt>
            <dd>{person.name}</dd>
            <dt>Email address</dt>
            <dd>{person.email}</dd>
            <dt>Assigned role</dt>
            <dd>{person.role}</dd>
          </dl>
          {stage === 'pending' ? (
            <>
              <p className="act-note">
                Use fictional values only. Choose <strong>Fill sample</strong> to try this without a real password.
              </p>
              <ActivationFields onActivate={onActivate} />
            </>
          ) : (
            <p className="act-note">
              {stage === 'expired'
                ? 'The 24-hour window has closed. Select Resend to try a new invitation.'
                : 'The directory now shows this sample account as active. The test password was discarded. Live sign-in is unavailable for preview accounts.'}
            </p>
          )}
          <button type="button" className={stage === 'pending' ? 'orbit-link' : 'orbit-submit'} onClick={onClose}>
            {stage === 'pending'
              ? 'Cancel activation'
              : invitations
                ? 'Back to invitations'
                : 'Back to user management'}
          </button>
        </section>
      </div>
    </dialog>,
    document.body,
  );
}
