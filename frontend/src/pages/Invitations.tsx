import { useEffect, useState, type FormEvent } from 'react';
import { listInvitations, saveInvitation, ApiError } from '../api/client';
import ConfirmAction from '../components/ConfirmAction';
import './invitations.css';
const states = ['pending', 'accepted', 'expired', 'revoked'] as const;
type Person = { full_name: string; email: string; role: 'analyst' | 'reviewer' };
export type Entry = Person & { id: string; status: (typeof states)[number]; at: number | null };
type Change = { action: 'create' | 'resend' | 'revoke'; person: Person; id?: string };
const titles = { create: 'Create invitation', resend: 'Resend invitation', revoke: 'Revoke invitation' };
function decode(raw: unknown): Entry[] {
  const items = Array.isArray(raw) ? raw : raw && typeof raw === 'object' && 'items' in raw ? raw.items : null;
  if (!Array.isArray(items)) throw Error();
  if (raw && typeof raw === 'object' && 'total' in raw && Number(raw.total) > items.length) throw Error();
  return items.map((item) => {
    const { id, email, full_name, role, status } = item;
    if (
      !['number', 'string'].includes(typeof id) ||
      !String(id).match(/^[\w-]+$/) ||
      typeof email !== 'string' ||
      typeof full_name !== 'string' ||
      !['reviewer', 'analyst'].includes(role) ||
      !states.includes(status)
    )
      throw Error();
    const date = Date.parse(
      status === 'accepted' ? item.accepted_at : status === 'revoked' ? item.revoked_at : item.expires_at,
    );
    return { id: String(id), email, full_name, role, status, at: Number.isFinite(date) ? date : null };
  });
}
export function LiveInvitations() {
  const [data, setData] = useState<Entry[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [rev, reload] = useState(0);
  useEffect(() => {
    let active = true;
    listInvitations()
      .then(decode)
      .then((rows) => {
        if (active) setData(rows);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [rev]);
  if (failed)
    return (
      <section role="alert">
        Could not load the full invitation list. Check the list before repeating any action.{' '}
        <button
          onClick={() => {
            setFailed(false);
            reload((v) => v + 1);
          }}
        >
          Retry
        </button>
      </section>
    );
  if (!data) return <p role="status">Loading invitations…</p>;
  return (
    <Invitations
      entries={data}
      onSave={async (change) => {
        await saveInvitation(change.action, change.person, change.id);
        setData(null);
        reload((v) => v + 1);
      }}
    />
  );
}
export function Invitations({
  entries,
  taken = [],
  onSave,
  advance,
  openSample,
}: {
  entries: Entry[];
  taken?: string[];
  onSave: (change: Change) => Promise<void>;
  advance?: () => void;
  openSample?: (email: string) => void;
}) {
  const [query, search] = useState('');
  const [status, filter] = useState('all');
  const [draft, edit] = useState(false);
  const [role, setRole] = useState<Person['role']>('analyst');
  const [change, review] = useState<Change | null>(null);
  const [error, fail] = useState('');
  const [notice, notify] = useState('');
  const [busy, wait] = useState(false);
  const rows = entries.filter(
    (e) =>
      (status === 'all' || e.status === status) &&
      [e.email, e.full_name, e.role].some((t) => t.toLowerCase().includes(query.trim().toLowerCase())),
  );
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const full_name = String(form.get('name')).trim(),
      email = String(form.get('email')).toLowerCase().trim();
    if (!full_name) return fail('Enter a full name.');
    if (advance && !/^[^@\s]+@example\.com$/.test(email))
      return fail('Use a fictional address ending in @example.com.');
    if (taken.includes(email) || entries.some((i) => i.email.toLowerCase() === email && i.status !== 'revoked'))
      return fail('This email already has an account or invitation. Resend an expired invitation from the list.');
    review({ action: 'create', person: { full_name, email, role } });
  }
  async function confirm() {
    if (!change || busy) return;
    wait(true);
    fail('');
    notify('');
    try {
      await onSave(change);
      edit(false);
      search('');
      filter('all');
      notify('Preview updated. No email was sent.');
    } catch (e) {
      fail(
        e instanceof ApiError && e.status === 409
          ? 'An account or invitation already exists.'
          : 'Could not confirm the action. Refresh the list before trying again.',
      );
    } finally {
      wait(false);
      review(null);
    }
  }
  return (
    <div className="um invitations">
      {advance && (
        <div className="um-note">
          <strong>Local preview</strong> · Use fictional @example.com addresses. No email is sent. Leaving
          Administration clears these records.
        </div>
      )}
      <section>
        <div className="um-line">
          <div>
            <h2>Employee invitations</h2>
            <p>Invite an analyst or reviewer and track activation.</p>
          </div>
          {!draft && (
            <button
              className="adm-grant"
              onClick={() => {
                edit(true);
                notify('');
                fail('');
                setRole('analyst');
              }}
            >
              + Invite employee
            </button>
          )}
        </div>
        {draft ? (
          <form onSubmit={submit} onInput={() => fail('')} autoComplete="off">
            <div className="um-fields">
              <label>
                Full name
                <input required name="name" maxLength={120} />
              </label>
              <label>
                Work email
                <input
                  required
                  name="email"
                  type="email"
                  maxLength={254}
                  placeholder={advance ? 'employee@example.com' : 'Work email address'}
                />
              </label>
              <label>
                Role
                <select value={role} onChange={(e) => setRole(e.target.value as Person['role'])}>
                  <option value="analyst">Analyst</option>
                  <option value="reviewer">Reviewer</option>
                </select>
              </label>
            </div>
            <p>
              {role === 'analyst'
                ? 'Grant monitoring areas separately after activation.'
                : 'Reviewers only see cases assigned to them.'}
            </p>
            <div className="adm-actions">
              <button
                type="button"
                onClick={() => {
                  edit(false);
                  fail('');
                }}
              >
                Cancel
              </button>
              <button className="adm-grant">Review invitation</button>
            </div>
          </form>
        ) : (
          <>
            <div className="invite-counts">
              {states.map((s) => (
                <button
                  key={s}
                  data-state={s}
                  aria-pressed={status === s}
                  onClick={() => filter(s === status ? 'all' : s)}
                >
                  <span>{s}</span>
                  <strong>{entries.filter((e) => e.status === s).length}</strong>
                </button>
              ))}
            </div>
            <div className="invite-tools">
              <label>
                Search invitations
                <input
                  type="search"
                  value={query}
                  placeholder="Name, email or role"
                  onChange={(e) => search(e.target.value)}
                />
              </label>
              <button
                disabled={!query && status === 'all'}
                onClick={() => {
                  search('');
                  filter('all');
                }}
              >
                Clear filters
              </button>
            </div>
            {!rows.length && (
              <div className="invite-empty">
                {entries.length
                  ? 'No invitations match these filters.'
                  : 'No invitations yet. Select Invite employee to get started.'}
              </div>
            )}
            {rows.map((p) => (
              <div className="um-row" key={p.id}>
                <div>
                  <strong>{p.full_name}</strong>
                  <p>{p.email}</p>
                </div>
                <span className="invite-role">{p.role}</span>
                <div>
                  <span className="um-pill" data-state={p.status}>
                    {p.status}
                  </span>
                  {p.at !== null && (
                    <p>
                      {p.status === 'pending' ? 'Expires ' : ''}
                      {new Date(p.at).toLocaleString()}
                    </p>
                  )}
                </div>
                <div className="um-buttons">
                  {advance && openSample && p.status === 'pending' && (
                    <button
                      className="adm-grant"
                      aria-label={'Preview activation ' + p.email}
                      onClick={() => {
                        notify('');
                        openSample(p.email);
                      }}
                    >
                      Preview activation
                    </button>
                  )}
                  {(p.status === 'pending' || p.status === 'expired') && (
                    <button
                      aria-label={'Resend ' + p.email}
                      onClick={() => review({ action: 'resend', person: p, id: p.id })}
                    >
                      Resend
                    </button>
                  )}
                  {p.status === 'pending' && (
                    <button
                      className="adm-remove"
                      aria-label={'Revoke ' + p.email}
                      onClick={() => review({ action: 'revoke', person: p, id: p.id })}
                    >
                      Revoke
                    </button>
                  )}
                </div>
              </div>
            ))}
            {advance && (
              <div className="um-line um-clock">
                <p>
                  Preview invitations expire after 24 hours. Select Preview activation to try the employee experience.
                </p>
                <button
                  onClick={() => {
                    advance();
                    notify('Preview clock advanced by 24 hours.');
                  }}
                >
                  Advance 24 hours
                </button>
              </div>
            )}
          </>
        )}
        {error && <p role="alert">{error}</p>}
        {advance && notice && <p role="status">{notice}</p>}
      </section>
      {change && (
        <ConfirmAction
          title={titles[change.action] + '?'}
          confirmLabel={titles[change.action]}
          danger={change.action === 'revoke'}
          onCancel={() => review(null)}
          busy={busy}
          onConfirm={confirm}
        >
          <strong>
            {change.person.full_name} · {change.person.role}
          </strong>
          <p>{change.person.email}</p>
          <p>
            {change.action === 'revoke'
              ? 'The link will stop working.'
              : change.action === 'resend'
                ? 'The previous link will be replaced.'
                : 'The employee must activate their account before signing in.'}
          </p>
          {advance && <p>Preview only. No email will be sent.</p>}
        </ConfirmAction>
      )}
    </div>
  );
}
