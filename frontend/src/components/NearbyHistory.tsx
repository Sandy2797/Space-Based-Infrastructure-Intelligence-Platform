import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDetection, listAllCases } from '../api/client';
import type { Case, LonLat } from '../api/types';
import { CHANGE_LABELS, STATUS_LABELS, fmtDate } from '../lib/labels';
import { metresBetween } from '../lib/distance';

const RADIUS_M = 250;
type Row = { c: Case; observed: string; metres: number };

/** Changes close to this case, oldest first. Grouped by distance only: the backend has no site id. */
export function NearbyHistory({ id, point }: { id: string; point: LonLat }) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [lon, lat] = point;

  useEffect(() => {
    let cancelled = false;
    setRows(null);
    setFailed(false);
    listAllCases()
      .then((all) => {
        const near = all
          .map((c) => ({ c, metres: Math.round(metresBetween([lon, lat], c.point)) }))
          .filter((n) => n.metres <= RADIUS_M);
        return Promise.all(
          near.map(async (n) => ({ ...n, observed: (await getDetection(n.c.detection_id)).observed_at })),
        );
      })
      .then((found) => !cancelled && setRows(found.sort((a, b) => a.observed.localeCompare(b.observed))))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [id, lon, lat]);

  return (
    <section className="card">
      <h2>Changes at this location over time</h2>
      {failed ? (
        <p role="alert">Could not load the location history.</p>
      ) : !rows ? (
        <p role="status">Loading…</p>
      ) : (
        <ul className="plain">
          {rows.map(({ c, observed, metres }) => (
            <li key={c.id}>
              {fmtDate(observed)}: {c.change_type ? CHANGE_LABELS[c.change_type] : 'Change'},{' '}
              {STATUS_LABELS[c.status].toLowerCase()} (
              {c.id === id ? 'this case' : <Link to={`/cases/${c.id}`}>open case, {metres} m away</Link>})
            </li>
          ))}
        </ul>
      )}
      <p className="muted small">
        Cases you can access within {RADIUS_M} m. Nearby changes may not be the same structure.
      </p>
    </section>
  );
}
