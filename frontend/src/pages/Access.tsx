import { useEffect, useState, type FormEvent } from 'react';
import { listAreas, setAreaAccess, USE_MOCK } from '../api/client';
import type { MonitoringArea } from '../api/types';
import { useViewer } from '../viewer';

/** The backend cannot list analysts or current grants, so the admin enters the analyst's user ID. */
export default function Access() {
  const { viewer } = useViewer();
  const [areas, setAreas] = useState<MonitoringArea[]>([]);
  const [area, setArea] = useState('');
  const [user, setUser] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    listAreas()
      .then(setAreas)
      .catch((e: Error) => setMessage(`Could not load the areas: ${e.message}`));
  }, []);

  if (viewer.role !== 'admin') return <p>Only an admin can manage analyst access.</p>;

  async function change(active: boolean) {
    setBusy(true);
    setMessage(null);
    const name = areas.find((a) => String(a.id) === area)?.name;
    try {
      await setAreaAccess(Number(area), user.trim(), active);
      setMessage(active ? `Access to ${name} granted.` : `Access to ${name} removed.`);
    } catch (e) {
      setMessage(`Could not save: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }
  const ready = !busy && area !== '' && user.trim() !== '';

  return (
    <>
      <h1>Analyst access</h1>
      <form
        className="card narrow"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (ready) void change(true);
        }}
      >
        <label>
          Monitoring area
          <select value={area} onChange={(e) => setArea(e.target.value)}>
            <option value="">Choose an area</option>
            {areas.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Analyst user ID
          <input value={user} onChange={(e) => setUser(e.target.value)} />
        </label>
        {USE_MOCK && <p className="muted small">With sample data, use ana-1.</p>}
        <div className="buttons">
          <button className="primary" disabled={!ready}>
            Grant access
          </button>
          <button type="button" disabled={!ready} onClick={() => change(false)}>
            Remove access
          </button>
        </div>
        {message && <p role="status">{message}</p>}
      </form>
    </>
  );
}
