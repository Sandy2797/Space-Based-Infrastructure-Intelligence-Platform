import { useState, type FormEvent } from 'react';
import { Directory } from './Directory';
import { Invitations, type Entry } from './Invitations';
import ActivationPreview from './ActivationPreview';
import ConfirmAction from '../components/ConfirmAction';
import './userPreview.css';

const permissions = {
  Analyst: 'An administrator must grant monitoring areas separately. Analysts cannot decide cases.',
  Reviewer: 'Reviewers can see and decide only cases assigned to them.',
};
type Role = keyof typeof permissions;
type Person = { name: string; email: string; role: Role };
type Account = Person & { status: 'Active' | 'Suspended' };
type Invite = Person & { expires: number };
type Action = 'Create invitation' | 'Resend' | 'Revoke' | 'Suspend' | 'Reactivate';
type Change = { action: Action; person: Person };
const initial: Account[] = [
  { name: 'Demo Analyst', email: 'analyst@example.com', role: 'Analyst', status: 'Active' },
  { name: 'Demo Reviewer', email: 'reviewer@example.com', role: 'Reviewer', status: 'Active' },
];
const ttl = 24 * 60 * 60 * 1000;
const messages: Record<Action, string> = {
  'Create invitation': 'The invitation stays pending until accepted. No email will be sent.',
  Resend: 'Replace the previous invitation and start a new 24-hour window.',
  Revoke: 'This invitation will no longer be available for acceptance.',
  Suspend: 'Mark this sample account as suspended. No sessions or case assignments will change.',
  Reactivate: 'Return this sample account to active status.',
};
export default function UserPreview({
  invitations = false,
  directory = false,
  hidden = false,
}: {
  invitations?: boolean;
  directory?: boolean;
  hidden?: boolean;
}) {
  const [archive, setArchive] = useState<Entry[]>([]);
  function saveHistory(person: Person, status: 'accepted' | 'revoked') {
    setArchive((old) => [
      {
        id: 'closed-' + old.length,
        full_name: person.name,
        email: person.email,
        role: person.role === 'Reviewer' ? 'reviewer' : 'analyst',
        status,
        at: now,
      },
      ...old,
    ]);
  }
  const [accounts, setAccounts] = useState(initial);
  const [invites, setInvites] = useState<Invite[]>([]);
  const [events, setEvents] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('All');
  const [role, setRole] = useState<Role>('Analyst');
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState('');
  const [change, setChange] = useState<Change | null>(null);
  const [preview, setPreview] = useState<{ person: Invite; stage: 'pending' | 'success' | 'expired' } | null>(null);
  const [now, setNow] = useState(Date.now);
  const entries = [
    ...invites.map((i) => ({ ...i, original: i, status: i.expires <= now ? 'Expired' : 'Pending' })),
    ...accounts,
  ];
  const rows = entries.filter(
    (p) =>
      (filter === 'All' || p.status === filter) &&
      [p.email, p.name, p.role].some((v) => v.toLowerCase().includes(query.trim().toLowerCase())),
  );
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const name = String(form.get('name')).trim();
    const email = String(form.get('email')).trim().toLowerCase();
    if (!name) return setError('Enter a full name.');
    if (!/^[^@\s]+@example\.com$/.test(email)) return setError('Use a fictional address ending in @example.com.');
    if (email === 'admin@example.com' || entries.some((p) => p.email === email))
      return setError('This email already has an account or invitation.');
    setError('');
    setChange({ action: 'Create invitation', person: { name, email, role } });
  }
  function confirm() {
    if (!change) return;
    const {
      action,
      person: { name, email, role: job },
    } = change;
    const person = { name, email, role: job };
    const rest = invites.filter((i) => i.email !== email);
    if (action === 'Create invitation' || action === 'Resend') {
      setInvites([{ ...person, expires: now + ttl }, ...rest]);
      setEditing(false);
      setRole('Analyst');
    } else if (action === 'Revoke') {
      saveHistory(person, 'revoked');
      setInvites(rest);
    } else
      setAccounts(
        accounts.map((p) => (p.email === email ? { ...p, status: action === 'Suspend' ? 'Suspended' : 'Active' } : p)),
      );
    setEvents([action + ' · ' + email + ' · ' + new Date(now).toLocaleString(), ...events]);
    setChange(null);
    setQuery('');
    setFilter('All');
  }
  function activate() {
    if (!preview || preview.stage !== 'pending' || !invites.includes(preview.person) || preview.person.expires <= now)
      return;
    const { name, email, role } = preview.person;
    saveHistory(preview.person, 'accepted');
    setInvites(invites.filter((i) => i !== preview.person));
    setAccounts([{ name, email, role, status: 'Active' }, ...accounts]);
    setEvents(['Sample activation · ' + email + ' · ' + new Date(now).toLocaleString(), ...events]);
    setQuery('');
    setFilter('All');
    setPreview({ ...preview, stage: 'success' });
  }
  if (hidden) return null;
  if (directory)
    return (
      <Directory
        preview
        currentId="sample-admin"
        users={[
          {
            id: 'sample-admin',
            full_name: 'Demo Administrator',
            email: 'admin@example.com',
            role: 'admin',
            status: 'active',
          },
          ...accounts.map((a) => ({
            id: a.email,
            full_name: a.name,
            email: a.email,
            role: a.role === 'Analyst' ? ('analyst' as const) : ('reviewer' as const),
            status: a.status.toLowerCase(),
          })),
        ]}
        onChange={async (user, status) => {
          setAccounts((previous) =>
            previous.map((a) =>
              a.email === user.id ? { ...a, status: status === 'active' ? 'Active' : 'Suspended' } : a,
            ),
          );
          setEvents((previous) => [
            (status === 'active' ? 'Reactivate' : 'Suspend') +
              ' · ' +
              user.email +
              ' · ' +
              new Date(now).toLocaleString(),
            ...previous,
          ]);
          setFilter('All');
          setQuery('');
        }}
      />
    );
  if (invitations)
    return (
      <>
        {preview && (
          <ActivationPreview invitations {...preview} onClose={() => setPreview(null)} onActivate={activate} />
        )}
        <Invitations
          openSample={(email) => {
            const person = invites.find((i) => i.email === email);
            if (person) setPreview({ person, stage: person.expires <= now ? 'expired' : 'pending' });
          }}
          entries={[
            ...invites.map((i): Entry => ({
              id: i.email,
              full_name: i.name,
              email: i.email,
              role: i.role === 'Reviewer' ? 'reviewer' : 'analyst',
              status: i.expires <= now ? 'expired' : 'pending',
              at: i.expires,
            })),
            ...archive,
          ]}
          taken={['admin@example.com', ...accounts.map((a) => a.email)]}
          advance={() => setNow(now + ttl)}
          onSave={async ({ action, person }) => {
            const p: Person = {
              email: person.email,
              name: person.full_name,
              role: person.role === 'analyst' ? 'Analyst' : 'Reviewer',
            };
            const rest = invites.filter((i) => i.email !== p.email);
            if (action === 'revoke') {
              saveHistory(p, 'revoked');
              setInvites(rest);
            } else setInvites([{ ...p, expires: now + ttl }, ...rest]);
            setEvents([action + ' · ' + p.email + ' · ' + new Date(now).toLocaleString(), ...events]);
            setFilter('All');
            setQuery('');
            setEditing(false);
          }}
        />
      </>
    );
  return (
    <div className="um">
      <div className="um-note">
        <strong>Test workspace</strong> · Fictional users only. No email, database or permission changes. Leaving
        Administration resets this preview.
      </div>
      <section>
        <div className="um-line">
          <div>
            <h2>User management</h2>
            <p>
              {accounts.filter((a) => a.status === 'Active').length} active ·{' '}
              {invites.filter((i) => i.expires > now).length} pending ·{' '}
              {accounts.filter((a) => a.status === 'Suspended').length} suspended
            </p>
          </div>
          {!editing && (
            <button className="adm-grant" onClick={() => setEditing(true)}>
              + Invite user
            </button>
          )}
        </div>
        {editing ? (
          <form onSubmit={submit} onInput={() => setError('')} autoComplete="off">
            <h3>Invite a team member</h3>
            <div className="um-fields">
              <label>
                Full name
                <input required name="name" maxLength={120} placeholder="Sample Employee" />
              </label>
              <label>
                Work email
                <input required name="email" type="email" maxLength={254} placeholder="employee@example.com" />
              </label>
              <label>
                Role
                <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
                  {Object.keys(permissions).map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </label>
            </div>
            <p>{permissions[role]}</p>
            <p>Use @example.com only. Administrator invitations are disabled in this preview.</p>
            {error && <p role="alert">{error}</p>}
            <div className="adm-actions">
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setError('');
                  setRole('Analyst');
                }}
              >
                Cancel invite
              </button>
              <button className="adm-grant">Review invitation</button>
            </div>
          </form>
        ) : (
          <>
            <div className="um-fields">
              <label>
                Search directory
                <input
                  type="search"
                  placeholder="Name, email or role"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </label>
              <label>
                Account or invitation status
                <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                  {['All', 'Active', 'Suspended', 'Pending', 'Expired'].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
            </div>
            {!rows.length && (
              <p>
                No matches.{' '}
                <button
                  onClick={() => {
                    setQuery('');
                    setFilter('All');
                  }}
                >
                  Clear filters
                </button>
              </p>
            )}
            {rows.map((p) => {
              const actions: Action[] =
                'expires' in p ? ['Resend', 'Revoke'] : [p.status === 'Active' ? 'Suspend' : 'Reactivate'];
              return (
                <div className="um-row" key={p.email}>
                  <div>
                    <strong>{p.name}</strong>
                    <p>{p.email}</p>
                  </div>
                  <span>{p.role}</span>
                  <div>
                    <span className="um-pill" data-state={p.status}>
                      {p.status}
                    </span>
                    {'expires' in p && (
                      <p>
                        {p.status === 'Pending' ? 'Expires' : 'Expired'} {new Date(p.expires).toLocaleString()}
                      </p>
                    )}
                  </div>
                  <div className="um-buttons">
                    {'original' in p && (
                      <button
                        className="adm-grant"
                        aria-label={
                          (p.status === 'Pending' ? 'Simulate acceptance ' : 'View expired invitation ') + p.email
                        }
                        onClick={() =>
                          setPreview({ person: p.original, stage: p.status === 'Pending' ? 'pending' : 'expired' })
                        }
                      >
                        {p.status === 'Pending' ? 'Simulate acceptance' : 'View expired invitation'}
                      </button>
                    )}
                    {actions.map((action) => (
                      <button
                        key={action}
                        aria-label={action + ' ' + p.email}
                        className={['Suspend', 'Revoke'].includes(action) ? 'adm-remove' : ''}
                        onClick={() => setChange({ action, person: p })}
                      >
                        {action}
                      </button>
                    ))}
                  </div>
                </div>
              );
            })}
            <div className="um-line um-clock">
              <p>Test clock · {new Date(now).toLocaleString()} · Invitations last 24 simulated hours.</p>
              <button onClick={() => setNow(now + ttl)}>Advance 24 hours</button>
            </div>
          </>
        )}
      </section>
      <section>
        <h2>Preview activity</h2>
        <div aria-live="polite">
          {events.length ? events.map((event, i) => <p key={events.length - i}>{event}</p>) : <p>No actions yet.</p>}
        </div>
      </section>
      {preview && <ActivationPreview {...preview} onClose={() => setPreview(null)} onActivate={activate} />}
      {change && (
        <ConfirmAction
          title={change.action + '?'}
          confirmLabel={change.action}
          onCancel={() => setChange(null)}
          onConfirm={confirm}
          danger={['Suspend', 'Revoke'].includes(change.action)}
        >
          <strong>
            {change.person.name} · {change.person.role}
          </strong>
          <p>{change.person.email}</p>
          <p>{messages[change.action]}</p>
        </ConfirmAction>
      )}
    </div>
  );
}
