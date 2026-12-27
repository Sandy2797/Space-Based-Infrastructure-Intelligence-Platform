import { useState, useRef, type FormEvent } from 'react';
import { resetPassword } from './api/client';
import logo from './assets/Logo.webp';
import './login.css';

export function readResetLink() {
  if (window.location.pathname !== '/reset-password') return null;
  const params = new URLSearchParams(window.location.hash.slice(1));
  const preview = import.meta.env.DEV && params.get('preview') === '1';
  // PR #28 sends a query parameter. Keep existing fragment links working.
  const tokens = [...params.getAll('token'), ...new URLSearchParams(window.location.search).getAll('token')];
  window.history.replaceState(null, '', '/reset-password');
  document.title = 'Reset password | Infrastructure Intelligence';
  const enabled = import.meta.env.VITE_USE_MOCK === 'false' && import.meta.env.VITE_PASSWORD_RECOVERY === 'true';
  return { preview, token: enabled && !preview && tokens.length === 1 ? tokens[0] : '' };
}

export default function ResetPassword({ token, preview }: { token: string; preview: boolean }) {
  const secret = useRef(token);
  const [state, setState] = useState<'ready' | 'busy' | 'invalid' | 'done'>(preview || token ? 'ready' : 'invalid');
  const [error, setError] = useState('');
  const [visible, setVisible] = useState(false);
  const busy = state === 'busy';
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (state !== 'ready') return;
    const form = e.currentTarget;
    const values = new FormData(form);
    const first = String(values.get('password') ?? '');
    const second = String(values.get('confirmation') ?? '');
    if (!first.trim() || Array.from(first).length < 16) return setError('Use at least 16 characters.');
    if (first !== second) return setError('The passwords do not match.');
    setError('');
    setVisible(false);
    setState('busy');
    try {
      const result = preview ? 'done' : await resetPassword(secret.current, first);
      if (result === 'done' || result === 'invalid') {
        form.reset();
        secret.current = '';
        setState(result);
        return;
      }
      setError(
        result === 'limited'
          ? 'Too many requests. Wait before trying again.'
          : 'Check your password and reset link, then try again.',
      );
    } catch {
      setError('We could not verify the reset. Try signing in or request a fresh link.');
    }
    setState('ready');
  }
  const title =
    state === 'done'
      ? preview
        ? 'Preview complete'
        : 'Password updated'
      : state === 'invalid'
        ? 'Reset link unavailable'
        : 'Create a new password';
  return (
    <main className="orbit-login">
      <section className="orbit-panel orbit-help" aria-labelledby="reset-title">
        <div className="orbit-mark">
          <img src={logo} alt="" />
        </div>
        <h1 id="reset-title" aria-live="polite">
          {title}
        </h1>
        {state === 'done' ? (
          <p className="orbit-sub" role="status">
            {preview ? 'No password was changed.' : 'Sign in with your new password.'}
          </p>
        ) : state === 'invalid' ? (
          <p className="orbit-sub" role="alert">
            Return to sign in and select Forgot password to request a new link. Open the latest email.
          </p>
        ) : (
          <>
            <p className="orbit-sub">
              {preview
                ? 'Local preview only. Use a fictional password. Nothing will be sent or saved by the app.'
                : 'Choose a unique password for your account.'}
            </p>
            <form onSubmit={submit}>
              {(['password', 'confirmation'] as const).map((name) => (
                <div key={name}>
                  <label htmlFor={name}>{name === 'password' ? 'New password' : 'Confirm new password'}</label>
                  <div className="orbit-field">
                    <input
                      type={visible ? 'text' : 'password'}
                      id={name}
                      name={name}
                      required
                      readOnly={busy}
                      autoComplete={preview ? 'off' : 'new-password'}
                      aria-describedby="reset-hint"
                      style={{ paddingInline: 14 }}
                    />
                  </div>
                </div>
              ))}
              <p id="reset-hint">Use at least 16 characters.</p>
              <button type="button" disabled={busy} aria-pressed={visible} onClick={() => setVisible(!visible)}>
                {visible ? 'Hide passwords' : 'Show passwords'}
              </button>
              {error && <p role="alert">{error}</p>}
              <button className="orbit-submit" type="submit" disabled={busy}>
                {busy ? 'Updating…' : preview ? 'Try preview' : 'Reset password'}
              </button>
            </form>
          </>
        )}
        <button type="button" disabled={busy} className="orbit-link" onClick={() => window.location.replace('/')}>
          Back to sign in
        </button>
      </section>
    </main>
  );
}
