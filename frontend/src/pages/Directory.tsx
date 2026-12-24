import { useState, useEffect } from 'react';
import { useViewer } from '../viewer';
import { listEmployees, setEmployeeStatus } from '../api/client';
import type { User } from '../api/types';
import ConfirmAction from '../components/ConfirmAction';
import './directory.css';

const roles = { admin: 'Administrator', analyst: 'Analyst', reviewer: 'Reviewer' };
const statuses = ['active', 'suspended', 'inactive'];
type Next = 'active' | 'suspended';
function decode(raw: unknown): User[] {
  const items = Array.isArray(raw) ? raw : raw && typeof raw === 'object' && 'items' in raw ? raw.items : null;
  if (
    !Array.isArray(items) ||
    (raw &&
      typeof raw === 'object' &&
      (('total' in raw && Number(raw.total) !== items.length) ||
        ('next' in raw && raw.next) ||
        ('has_more' in raw && raw.has_more)))
  )
    throw Error();
  const seen = new Set<string>();
  return items.map(({ id, full_name, email, role, status }) => {
    if (
      typeof id !== 'string' ||
      !id.match(/^[\w-]+$/) ||
      seen.has(id) ||
      typeof email !== 'string' ||
      !email ||
      (full_name != null && typeof full_name !== 'string') ||
      !Object.keys(roles).includes(role) ||
      !statuses.includes(status)
    )
      throw Error();
    seen.add(id);
    return { id, full_name, email, role, status };
  });
}

export function LiveDirectory() {
  const { viewer } = useViewer();
  const [rows, setRows] = useState<User[] | null>(null);
  const [version, refresh] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    listEmployees()
      .then(decode)
      .then((list) => {
        if (active) setRows(list);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [version]);
  if (failed)
    return (
      <section role="alert">
        Could not verify the complete directory. Refresh before repeating any action.{' '}
        <button
          onClick={() => {
            setFailed(false);
            refresh((v) => v + 1);
          }}
        >
          Retry
        </button>
      </section>
    );
  if (!rows) return <p role="status">Loading employees…</p>;
  return (
    <Directory
      currentId={viewer.id}
      users={rows}
      onChange={async (user, status) => {
        try {
          await setEmployeeStatus(user.id, status);
          const updated = decode(await listEmployees());
          setRows(updated);
          if (!updated.some((u) => u.id === user.id && u.status === status)) throw Error();
        } catch {
          setFailed(true);
          throw Error();
        }
      }}
    />
  );
}
function blocked(u: User, users: User[], id: string) {
  if (u.id === id) return 'Your account';
  if (u.status === 'inactive') return 'Inactive account';
  if (
    u.role === 'admin' &&
    u.status === 'active' &&
    !users.some((v) => v.id !== u.id && v.role === 'admin' && v.status === 'active')
  )
    return 'Last active administrator';
  return '';
}
export function Directory({
  users,
  currentId,
  preview = false,
  onChange,
}: {
  users: User[];
  currentId: string;
  preview?: boolean;
  onChange: (user: User, status: Next) => Promise<void>;
}) {
  const [query, search] = useState('');
  const [role, setRole] = useState('');
  const [status, filter] = useState('');
  const [pending, select] = useState<User | null>(null);
  const [busy, wait] = useState(false);
  const [notice, notify] = useState('');
  const [error, fail] = useState(false);
  const rows = users.filter(
    (u) =>
      (!role || role === u.role) &&
      (!status || status === u.status) &&
      [u.email, u.full_name || ''].some((s) => s.toLowerCase().includes(query.trim().toLowerCase())),
  );
  function clear() {
    filter('');
    setRole('');
    search('');
  }
  async function confirm() {
    if (!pending || busy) return;
    const u = users.find((x) => x.id === pending.id);
    if (!u || blocked(u, users, currentId) || u.status !== pending.status) {
      select(null);
      fail(true);
      return;
    }
    const next = u.status === 'active' ? 'suspended' : 'active';
    wait(true);
    fail(false);
    notify('');
    try {
      await onChange(u, next);
      notify((preview ? 'Preview updated. ' : '') + u.email + ' is now ' + next + '.');
      filter('');
    } catch {
      fail(true);
    } finally {
      wait(false);
      select(null);
    }
  }
  return (
    <div className="um directory">
      {preview && (
        <div className="um-note">
          <strong>Local preview</strong> · Fictional accounts only. Changes reset when you leave Administration. Live
          access stays unchanged.
        </div>
      )}
      <section>
        <div className="um-line">
          <div>
            <h2>Employee directory</h2>
            <p>Manage existing accounts. Pending invitations appear under Invitations.</p>
          </div>
        </div>
        <div className="dir-counts" role="group" aria-label="Account status">
          {['', ...statuses].map((s) => (
            <button key={s} aria-pressed={s === status} onClick={() => filter(s === status ? '' : s)}>
              <span>{s || 'All employees'}</span>
              <strong>{users.filter((u) => !s || u.status === s).length}</strong>
            </button>
          ))}
        </div>
        <div className="dir-tools">
          <label>
            Search employees
            <input type="search" value={query} placeholder="Name or email" onChange={(e) => search(e.target.value)} />
          </label>
          <label>
            Employee role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="">All roles</option>
              {Object.entries(roles).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <button disabled={!query && !role && !status} onClick={clear}>
            Clear filters
          </button>
        </div>
        {notice && <p role="status">{notice}</p>}
        {error && <p role="alert">Could not confirm the change. Reload the directory before retrying.</p>}
        {!rows.length && (
          <p className="dir-empty">{users.length ? 'No employees match these filters.' : 'No employees to display.'}</p>
        )}
        {rows.map((u) => {
          const name = u.full_name?.trim() || u.email;
          const action = u.status === 'active' ? 'Suspend' : 'Reactivate';
          const reason = blocked(u, users, currentId);
          return (
            <div className="dir-row" key={u.id}>
              <div className="dir-person">
                <span aria-hidden="true">
                  {name
                    .split('@')[0]
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((part) => part[0])
                    .join('')
                    .toUpperCase()}
                </span>
                <div>
                  <strong>{name}</strong>
                  {name !== u.email && <p>{u.email}</p>}
                </div>
              </div>
              <span>{roles[u.role]}</span>
              <span className="um-pill" data-state={u.status}>
                {u.status}
              </span>
              {reason ? (
                <span className="dir-reason">{reason}</span>
              ) : (
                <button
                  disabled={busy}
                  className={action === 'Suspend' ? 'adm-remove' : ''}
                  aria-label={action + ' ' + u.email}
                  onClick={() => {
                    select(u);
                    notify('');
                    fail(false);
                  }}
                >
                  {action}
                </button>
              )}
            </div>
          );
        })}
      </section>
      {pending && (
        <ConfirmAction
          title={pending.status === 'active' ? 'Suspend account?' : 'Reactivate account?'}
          confirmLabel={pending.status === 'active' ? 'Suspend' : 'Reactivate'}
          danger={pending.status === 'active'}
          busy={busy}
          onCancel={() => select(null)}
          onConfirm={confirm}
        >
          <strong>
            {pending.full_name} · {roles[pending.role]}
          </strong>
          <p>{pending.email}</p>
          <p>
            {preview
              ? 'This changes only the sample directory. No live permissions, sessions or case assignments will change.'
              : pending.status === 'active'
                ? 'This employee will lose sign-in access.'
                : 'This employee will be able to sign in again. Review their access before continuing.'}
          </p>
          {pending.role === 'reviewer' && pending.status === 'active' && (
            <p>Review open case assignments for reassignment.</p>
          )}
        </ConfirmAction>
      )}
    </div>
  );
}
