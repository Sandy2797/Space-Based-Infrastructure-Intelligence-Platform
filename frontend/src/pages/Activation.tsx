import { useState, useRef } from 'react';
import { acceptInvitation } from '../api/client';
import { ActivationFields } from './ActivationPreview';
import logo from '../assets/Logo.webp';

export function readInvitation() {
  if (location.pathname !== '/activate') return null;
  const args = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, '', '/activate');
  document.title = 'Employee activation · Infrastructure Intelligence';
  const preview = import.meta.env.DEV && args.get('preview') === '1';
  const enabled = import.meta.env.VITE_USE_MOCK === 'false' && import.meta.env.VITE_INVITATIONS === 'true';
  const values = args.getAll('token');
  return { preview, token: !preview && enabled && values.length === 1 ? values[0] : '' };
}
export default function Activation({ preview, token }: { preview: boolean; token: string }) {
  const [state, show] = useState<'pending' | 'success' | 'invalid'>(preview || token ? 'pending' : 'invalid');
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  const locked = useRef(false);
  async function submit(password: string, confirmation: string) {
    if (locked.current || state !== 'pending') return;
    locked.current = true;
    wait(true);
    fail('');
    try {
      const result = preview ? 'success' : await acceptInvitation(token, password, confirmation);
      if (result === 'success' || result === 'invalid') show(result);
      else
        fail(
          result === 'limited'
            ? 'Too many requests. Please wait before trying again.'
            : 'Check the password requirements and your invitation.',
        );
    } catch {
      fail('Activation could not be confirmed. Try signing in or contact your administrator.');
    } finally {
      wait(false);
      locked.current = false;
    }
  }
  return (
    <main className="orbit-login act-page">
      <section className="orbit-panel" aria-labelledby="activation-title">
        <div className="orbit-mark">
          <img src={logo} alt="Space-Based Infrastructure Intelligence" />
        </div>
        <div className="act-kicker">{preview ? 'Local preview' : 'Employee invitation'}</div>
        <h1 aria-live="polite" id="activation-title">
          {state === 'pending'
            ? 'Activate your account'
            : state === 'invalid'
              ? 'Invitation unavailable'
              : preview
                ? 'Preview complete'
                : 'Account activated'}
        </h1>
        {state === 'pending' ? (
          <>
            {preview ? (
              <>
                <dl>
                  <dt>Full name</dt>
                  <dd>Ahmed Mohamed</dd>
                  <dt>Email address</dt>
                  <dd>ahmed@example.com</dd>
                  <dt>Assigned role</dt>
                  <dd>Analyst</dd>
                </dl>
                <p className="act-note">Use Fill sample. No account will be created or email sent.</p>
              </>
            ) : (
              <p className="act-note">
                Use your latest invitation. Your administrator has already assigned your work email and role.
              </p>
            )}
            <ActivationFields onActivate={submit} sample={preview} busy={busy} />
            {error && <p role="alert">{error}</p>}
          </>
        ) : (
          <p className="act-note">
            {state === 'invalid'
              ? 'Open the latest invitation from your administrator. If you already activated your account, sign in. Otherwise, request a new invitation.'
              : preview
                ? 'No account was created. This preview does not change your sign-in details.'
                : 'Sign in with your invited work email and new password.'}
          </p>
        )}
        <button
          className={state === 'pending' ? 'orbit-link' : 'orbit-submit'}
          disabled={busy}
          onClick={() => window.location.replace('/')}
        >
          Back to sign in
        </button>
      </section>
    </main>
  );
}
