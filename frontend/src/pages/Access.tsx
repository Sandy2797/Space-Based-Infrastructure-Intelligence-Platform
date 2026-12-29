import AssetReview from './AssetReview';
import ConfirmAction from '../components/ConfirmAction';
import { useEffect, useState, useRef } from 'react';
import { listAreas, setAreaAccess, USE_MOCK } from '../api/client';
import type { MonitoringArea, Geometry } from '../api/types';
import { useViewer } from '../viewer';
import './administration.css';
import { LiveInvitations } from './Invitations';
import { LiveDirectory } from './Directory';
import UserPreview from './UserPreview';

function Boundary({ geometry }: { geometry: Geometry }) {
  if (!geometry || geometry.type === 'Point') return <p>No boundary available.</p>;
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  const points = polygons.flat(2);
  if (!points.length) return <p>No boundary available.</p>;
  let west = Infinity,
    east = -Infinity,
    south = Infinity,
    north = -Infinity;
  for (const [x, y] of points) {
    west = Math.min(west, x);
    east = Math.max(east, x);
    south = Math.min(south, y);
    north = Math.max(north, y);
  }
  const lonScale = Math.cos(((south + north) * Math.PI) / 360);
  const scale = Math.min(316 / ((east - west) * lonScale), 136 / (north - south));
  if (!Number.isFinite(scale)) return <p>No boundary available.</p>;
  return (
    <svg role="img" aria-label="Selected monitoring area outline" viewBox="0 0 360 180">
      {polygons.map((polygon, i) => (
        <path
          key={i}
          fillRule="evenodd"
          d={polygon
            .filter((ring) => ring.length)
            .map(
              (ring) =>
                'M' +
                ring
                  .map(([x, y]) =>
                    [180 + (x - (west + east) / 2) * scale * lonScale, 90 - (y - (north + south) / 2) * scale].join(
                      ',',
                    ),
                  )
                  .join(' L') +
                ' Z',
            )
            .join(' ')}
        />
      ))}
    </svg>
  );
}

type Request = { area: MonitoringArea; id: string; active: boolean };
function describe(result: unknown, request: Request) {
  if (USE_MOCK) return 'Sample request completed. Live permissions were unchanged.';
  const reply = result as Record<string, unknown> | null;
  if (
    !reply ||
    reply.user_id !== request.id ||
    reply.monitoring_area_id !== request.area.id ||
    reply.active !== request.active ||
    typeof reply.changed !== 'boolean'
  )
    return null;
  if (!reply.changed) return request.active ? 'This user already had access.' : 'This user already had no access.';
  return request.active ? 'Access granted.' : 'Access removed.';
}

export default function Access() {
  const { viewer } = useViewer();
  return viewer.role === 'admin' ? (
    <AccessForm key={viewer.id} />
  ) : (
    <p role="alert">Only an admin can manage analyst access.</p>
  );
}

function AccessForm() {
  const limited = import.meta.env.VITE_PILOT_TARGET === 'production';
  const [tab, setTab] = useState(limited ? 'assets' : 'areas');
  const live = !USE_MOCK && import.meta.env.VITE_INVITATIONS === 'true';
  const dev = import.meta.env.DEV;
  const assets = !USE_MOCK && import.meta.env.VITE_ASSET_REVIEW === 'true';
  const directoryLive = !USE_MOCK && import.meta.env.VITE_EMPLOYEE_DIRECTORY === 'true';
  return (
    <article className="adm">
      <h1>Administration</h1>
      {(dev || live || directoryLive || assets) && (
        <div className="um-tabs" role="group" aria-label="Administration views">
          {!limited && <button aria-pressed={tab === 'areas'} onClick={() => setTab('areas')}>
            Area access
          </button>}
          {assets && (
            <button aria-pressed={tab === 'assets'} onClick={() => setTab('assets')}>
              Asset review
            </button>
          )}
          {(dev || live) && (
            <button aria-pressed={tab === 'invites'} onClick={() => setTab('invites')}>
              {live ? 'Invitations' : 'Invitations · Preview'}
            </button>
          )}
          {(dev || directoryLive) && (
            <button aria-pressed={tab === 'directory'} onClick={() => setTab('directory')}>
              {directoryLive ? 'Employee directory' : 'Employee directory · Preview'}
            </button>
          )}
          {dev && !directoryLive && (
            <button aria-pressed={tab === 'users'} onClick={() => setTab('users')}>
              User management · Preview
            </button>
          )}
        </div>
      )}
      {dev && (
        <UserPreview
          hidden={tab !== 'users' && (tab !== 'invites' || live) && (tab !== 'directory' || directoryLive)}
          directory={tab === 'directory' && !directoryLive}
          invitations={tab === 'invites' && !live}
        />
      )}
      {directoryLive && tab === 'directory' && <LiveDirectory />}
      {live && tab === 'invites' && <LiveInvitations />}
      {assets && (
        <div hidden={tab !== 'assets'}>
          <AssetReview active={tab === 'assets'} />
        </div>
      )}
      {tab === 'areas' && <AreaAccess />}
    </article>
  );
}

function AreaAccess() {
  const [areas, setAreas] = useState<MonitoringArea[] | null>(null);
  const [loadError, setLoadError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [area, setArea] = useState('');
  const [user, setUser] = useState('');
  const [pending, setPending] = useState<Request | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ text: string; error: boolean } | null>(null);

  const input = useRef<HTMLInputElement>(null);
  const selected = areas?.find((a) => String(a.id) === area);
  const id = user.trim();
  const invalid =
    id.length > 36 || /[\s/?#\\]/.test(id) || id === '.' || id === '..' || (USE_MOCK && id !== '' && id !== 'ana-1');
  const ready = !!selected && !!id && !invalid && !pending && !busy;
  useEffect(() => {
    let cancelled = false;
    listAreas()
      .then((rows) => {
        if (!cancelled) setAreas([...rows].sort((a, b) => a.name.localeCompare(b.name)));
      })
      .catch((e: Error) => {
        if (!cancelled) setLoadError(e.message || 'Please retry.');
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);
  function review(active: boolean) {
    if (!ready || !selected) return;
    setNotice(null);
    setPending({ area: selected, id, active });
  }
  function dismiss() {
    setPending(null);
    requestAnimationFrame(() => input.current?.focus());
  }
  async function save() {
    if (!pending || busy) return;
    setBusy(true);
    try {
      const result = await setAreaAccess(pending.area.id, pending.id, pending.active);
      const text = describe(result, pending);
      setNotice({
        error: !text,
        text:
          (text ?? 'Could not verify the response. Check with an administrator before retrying.') +
          ' · ' +
          pending.area.name +
          ' (#' +
          pending.area.id +
          ') · ' +
          pending.id,
      });
      if (text) setUser('');
    } catch (e) {
      const err = e as Error & { status?: number };
      const message =
        err.status === 409 && pending.active
          ? 'Only active analysts can receive access.'
          : err.status === 403
            ? 'Administrator permission is required.'
            : err.status === 404
              ? 'The user, area or access endpoint was not found. Check the IDs and backend version.'
              : 'Could not confirm the change. ' + err.message;
      setNotice({ error: true, text: message });
    } finally {
      setBusy(false);
      dismiss();
    }
  }

  return (
    <>
      <p>Manage analyst access to cases by monitoring area.</p>
      {loadError ? (
        <div role="alert">
          Could not load monitoring areas. {loadError}{' '}
          <button
            onClick={() => {
              setLoadError('');
              setAttempt(attempt + 1);
            }}
          >
            Retry
          </button>
        </div>
      ) : !areas ? (
        <p className="sb-loading" role="status">
          Loading monitoring areas…
        </p>
      ) : areas.length === 0 ? (
        <p role="status">No monitoring areas are available.</p>
      ) : (
        <div className="adm-grid">
          <section>
            <h2>Analyst access</h2>
            <label htmlFor="adm-area">Monitoring area</label>
            <select
              id="adm-area"
              disabled={!!pending}
              value={area}
              onChange={(e) => {
                setArea(e.target.value);
                setNotice(null);
              }}
            >
              <option value="">Choose an area</option>
              {areas.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} · #{a.id}
                </option>
              ))}
            </select>
            <label htmlFor="adm-user">Analyst user ID</label>
            <input
              id="adm-user"
              ref={input}
              disabled={!!pending}
              value={user}
              onChange={(e) => {
                setUser(e.target.value);
                setNotice(null);
              }}
              autoComplete="off"
              spellCheck={false}
              aria-describedby="adm-help"
              aria-invalid={invalid}
              placeholder="Enter the user ID"
            />
            <p id="adm-help">
              {USE_MOCK
                ? 'Use ana-1 for the sample analyst.'
                : 'Use the account ID supplied by your team. The analyst directory is unavailable here.'}
            </p>
            {invalid && (
              <p role="alert">
                {USE_MOCK
                  ? 'Enter ana-1.'
                  : 'Check the user ID. Use up to 36 characters without spaces or URL separators.'}
              </p>
            )}
            {pending ? (
              <ConfirmAction
                title={pending.active ? 'Grant access to this area?' : 'Remove access to this area?'}
                confirmLabel={pending.active ? 'Confirm grant' : 'Confirm removal'}
                onCancel={dismiss}
                onConfirm={save}
                busy={busy}
                danger={!pending.active}
              >
                <dl>
                  <dt>Area</dt>
                  <dd>
                    {pending.area.name} · #{pending.area.id}
                  </dd>
                  <dt>User ID</dt>
                  <dd>{pending.id}</dd>
                </dl>
                <p>
                  {pending.active
                    ? 'The analyst will be able to view cases in this area.'
                    : 'This removes the analyst’s grant for this area. Other areas are unchanged.'}
                </p>
              </ConfirmAction>
            ) : (
              <div className="adm-actions">
                <button disabled={!ready} className="adm-grant" onClick={() => review(true)}>
                  Grant access
                </button>
                <button disabled={!ready} className="adm-remove" onClick={() => review(false)}>
                  Remove access
                </button>
              </div>
            )}
            {notice && <div role={notice.error ? 'alert' : 'status'}>{notice.text}</div>}
          </section>
          <aside>
            <h2>Area preview</h2>
            <div className="adm-outline">
              {selected ? (
                <Boundary geometry={selected.geometry} />
              ) : (
                <span>Choose an area to preview its boundary.</span>
              )}
            </div>
            {selected && (
              <div className="adm-name">
                <strong>{selected.name}</strong>
                <span>Area #{selected.id}</span>
              </div>
            )}
            <h3>Before changing access</h3>
            <p>
              Verify the area and account ID. This screen cannot list existing grants. Only active analysts can receive
              access.
            </p>
          </aside>
        </div>
      )}
    </>
  );
}
