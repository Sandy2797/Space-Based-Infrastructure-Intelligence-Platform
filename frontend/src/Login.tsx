import { useState, useRef, useLayoutEffect, type FormEvent } from 'react';
import { login, requestPasswordReset } from './api/client';
import type { User } from './api/types';
import logo from './assets/Logo.webp';
import './login.css';

const paths = {
  mail: 'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM3 7l9 6 9-6',
  lock: 'M6 10h12q2 0 2 2v8q0 1-2 1H6q-2 0-2-2v-7q0-2 2-2ZM7 10V7a5 5 0 0 1 10 0v3M12 14v3',
  eye: 'M2 12Q12 -3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hidden: 'M3 3l18 18M9 5q7-2 13 7l-3 4M5 7l-3 5q6 9 14 6',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  target: 'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM12 1v5m0 12v5M1 12h5m12 0h5M12 11v2',
};
function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
const request =
  'Hello, I need help resetting my Space-Based Infrastructure Intelligence password. Please let me know how to verify my identity and recover access.';

export default function Login({ notice, onSignedIn }: { notice: string | null; onSignedIn: (u: User) => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [help, setHelp] = useState(false);
  const [visible, setVisible] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [sent, setSent] = useState(false);
  const recoveryEnabled =
    import.meta.env.VITE_USE_MOCK === 'false' && import.meta.env.VITE_PASSWORD_RECOVERY === 'true';
  const title = useRef<HTMLHeadingElement>(null);
  const switched = useRef(false);
  useLayoutEffect(() => {
    if (switched.current) title.current?.focus();
  }, [help]);
  function switchView() {
    setHelp(!help);
    setSent(false);
    setPassword('');
    setVisible(false);
    setError(null);
    setFeedback('');
    switched.current = true;
  }
  async function copyRequest() {
    try {
      await navigator.clipboard.writeText(request);
      setFeedback('Copied. Send the request to your administrator.');
    } catch {
      setFeedback('Select the text above and copy it manually.');
    }
  }
  async function recover(e: FormEvent) {
    e.preventDefault();
    if (!recoveryEnabled || busy || sent) return;
    setBusy(true);
    setError(null);
    try {
      await requestPasswordReset(email);
      setSent(true);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await login(email, password));
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="orbit-login">
      <div className="orbit-location" aria-hidden="true">
        <Icon name="target" /> Nile Delta, Egypt <span /> 30° N &nbsp; 31° E
      </div>
      <section className="orbit-panel" aria-labelledby="orbit-title">
        <div className="orbit-mark">
          <img src={logo} alt="" />
        </div>
        <h1 id="orbit-title" ref={title} tabIndex={-1}>
          {help ? 'Forgot your password?' : <>Welcome to Space-Based Infrastructure Intelligence</>}
        </h1>
        {help ? (
          <div className="orbit-help">
            {recoveryEnabled &&
              (sent ? (
                <p role="status">
                  If an account is eligible, you’ll receive a password reset link by email. Check your spam folder too.
                </p>
              ) : (
                <form onSubmit={recover}>
                  <p className="orbit-sub">Enter your work email to request a reset link.</p>
                  <label htmlFor="reset-email">Email address</label>
                  <div className="orbit-field">
                    <Icon name="mail" />
                    <input
                      id="reset-email"
                      type="email"
                      autoComplete="email"
                      required
                      placeholder="you@example.com"
                      value={email}
                      disabled={busy}
                      onChange={(event) => setEmail(event.target.value)}
                    />
                  </div>
                  {error && <p role="alert">{error}</p>}
                  <button className="orbit-submit" type="submit" disabled={busy}>
                    {busy ? 'Requesting link…' : 'Send reset link'}
                  </button>
                </form>
              ))}
            <details open={!recoveryEnabled}>
              <summary>Get help from your administrator</summary>
              <p>
                Send this request to your platform administrator through your usual team channel. Never include your
                password.
              </p>
              <blockquote>{request}</blockquote>
              <button className="orbit-submit" type="button" onClick={copyRequest}>
                Copy request
              </button>
              <p role="status">{feedback}</p>
            </details>
            <button type="button" className="orbit-link" disabled={busy} onClick={switchView}>
              Back to sign in
            </button>
          </div>
        ) : (
          <form onSubmit={submit}>
            <p className="orbit-sub">Sign in to your account</p>
            <a href="/explore" className="orbit-link">Open the public satellite explorer ↗</a>
            {notice && <p role="status">{notice}</p>}
            <label htmlFor="orbit-email">Email address</label>
            <div className="orbit-field">
              <Icon name="mail" />
              <input
                type="email"
                id="orbit-email"
                placeholder="you@example.com"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <label htmlFor="orbit-password">Password</label>
            <div className="orbit-field">
              <Icon name="lock" />
              <input
                id="orbit-password"
                type={visible ? 'text' : 'password'}
                placeholder="Enter your password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="orbit-eye"
                aria-label={visible ? 'Hide password' : 'Show password'}
                onClick={() => setVisible(!visible)}
              >
                <Icon name={visible ? 'hidden' : 'eye'} />
              </button>
            </div>
            <button type="button" className="orbit-link" disabled={busy} onClick={switchView}>
              Forgot password?
            </button>
            {error && <p role="alert">{error}</p>}
            <button type="submit" className="orbit-submit" disabled={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
              <Icon name="arrow" />
            </button>
            <a href="/explore" style={{display:'block',textAlign:'center',marginTop:18,color:'#076468',fontWeight:700}}>Explore satellite imagery as a guest →</a>
          </form>
        )}
      </section>
    </main>
  );
}
