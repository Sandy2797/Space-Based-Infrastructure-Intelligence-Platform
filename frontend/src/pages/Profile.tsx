import { useState, type FormEvent } from 'react';
import { useViewer } from '../viewer';
import { ApiError, changePassword, USE_MOCK } from '../api/client';
import './profile.css';

function checks(current: string, next: string, confirmation: string) {
  return [
    !!next.trim() && Array.from(next).length >= 16,
    !!current && !!next && current !== next,
    !!next && next === confirmation,
  ];
}
const rules = ['At least 16 characters', 'Different from your current password', 'New passwords match'];
const guidance = {
  admin: 'Account details are read-only here. Use your organization’s account management process to request changes.',
  analyst: 'Ask your administrator to update your details or change your monitoring areas.',
  reviewer: 'Ask your administrator to update your details or change your case assignments.',
};

export default function Profile() {
  const { viewer, signOut } = useViewer();
  const live = !USE_MOCK && import.meta.env.VITE_CHANGE_PASSWORD === 'true';
  const preview = !live && import.meta.env.DEV;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);
  const [visible, setVisible] = useState([false, false, false]);
  const [met, setMet] = useState(checks('', '', ''));
  const initials = viewer.label
    .trim()
    .split('@')[0]
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
  const fields = ['Current password', 'New password', 'Confirm new password'];
  function clear() {
    setVisible([false, false, false]);
    setMet(checks('', '', ''));
    setError('');
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || done || (!live && !preview)) return;
    const form = e.currentTarget;
    const data = new FormData(form);
    const [current, next, confirmation] = fields.map((_, i) => String(data.get('field' + i) ?? ''));
    const [longEnough, different, matches] = checks(current, next, confirmation);
    if (!longEnough) return setError('Use at least 16 characters.');
    if (!different) return setError('Choose a password different from your current one.');
    if (!matches) return setError('The new passwords do not match.');
    setBusy(true);
    setError('');
    setVisible([false, false, false]);
    try {
      if (live) await changePassword(current, next, confirmation);
      form.reset();
      setDone(true);
      if (live) signOut();
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      setError(
        status === 429
          ? 'Too many requests. Please wait and try again.'
          : status === 401
            ? 'Check your current password or sign in again.'
            : [400, 403, 422].includes(status)
              ? 'Check your current password and the new password requirements.'
              : 'Could not confirm the change. Check your connection or contact your administrator.',
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="account-page">
      <h1>My profile</h1>
      <div className="account-grid">
        <section className="account-details">
          <h2>Account details</h2>
          <div className="account-initials" aria-hidden="true">
            {initials}
          </div>
          <dl>
            {[
              ['Name', viewer.label],
              ['Email address', viewer.email || 'Unavailable in sample data'],
              ['Role', viewer.role === 'admin' ? 'Administrator' : viewer.role === 'analyst' ? 'Analyst' : 'Reviewer'],
            ].map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{k === 'Role' ? <span className={'account-role role-' + viewer.role}>{v}</span> : v}</dd>
              </div>
            ))}
          </dl>
          <p className="account-guidance">{guidance[viewer.role]}</p>
        </section>
        <section>
          <h2>Change password</h2>
          {done ? (
            <p role="status">
              {preview ? 'Preview complete. Your password is unchanged.' : 'Password updated. Sign in again.'}
            </p>
          ) : !live && !preview ? (
            <p>Password changes are unavailable here. Contact your organization’s support team.</p>
          ) : (
            <>
              <p className="account-info">
                {preview
                  ? 'Local preview only. Use fictional passwords. Nothing is sent or changed.'
                  : 'After a successful change, you’ll need to sign in again.'}
              </p>
              <form
                onSubmit={submit}
                onReset={clear}
                onChange={(e) => {
                  const data = new FormData(e.currentTarget);
                  const values = fields.map((_, i) => String(data.get('field' + i) ?? ''));
                  setMet(checks(values[0], values[1], values[2]));
                  setError('');
                }}
              >
                {fields.map((label, i) => (
                  <div key={label}>
                    <label htmlFor={'field' + i}>{label}</label>
                    <div className="account-field">
                      <input
                        id={'field' + i}
                        name={'field' + i}
                        required
                        readOnly={busy}
                        type={visible[i] ? 'text' : 'password'}
                        autoComplete={preview ? 'off' : i === 0 ? 'current-password' : 'new-password'}
                        aria-describedby="account-rules"
                      />
                      <button
                        type="button"
                        className="account-eye"
                        aria-label={(visible[i] ? 'Hide ' : 'Show ') + label.toLowerCase()}
                        disabled={busy}
                        onClick={() => setVisible((old) => old.map((v, j) => (j === i ? !v : v)))}
                      >
                        <svg
                          width="21"
                          height="21"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          aria-hidden="true"
                        >
                          <path d="M2 12Q12 -3 22 12Q12 27 2 12Z" />
                          <circle cx="12" cy="12" r="3" />
                          {visible[i] && <path d="M3 3L21 21" />}
                        </svg>
                      </button>
                    </div>
                  </div>
                ))}
                <ul id="account-rules" aria-live="polite" aria-label="Password requirements">
                  {rules.map((rule, i) => (
                    <li key={rule} data-met={met[i]}>
                      <span aria-hidden="true">{met[i] ? '✓' : ''}</span>
                      <span className="account-sr">{met[i] ? 'Met. ' : 'Required. '}</span>
                      {rule}
                    </li>
                  ))}
                </ul>
                {error && <p role="alert">{error}</p>}
                <div className="account-actions">
                  <button type="submit" disabled={busy}>
                    {busy ? 'Updating…' : preview ? 'Try preview' : 'Update password'}
                  </button>
                  <button type="reset" disabled={busy}>
                    Clear fields
                  </button>
                </div>
              </form>
            </>
          )}
          {done && preview && (
            <button
              onClick={() => {
                clear();
                setDone(false);
              }}
            >
              Try again
            </button>
          )}
        </section>
      </div>
    </section>
  );
}
