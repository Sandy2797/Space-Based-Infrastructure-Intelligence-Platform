import { downloadCsv } from '../lib/csv';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listAllCases } from '../api/client';
import type { Case, CaseStatus } from '../api/types';
import { StatusPill } from '../components/Pills';
import { CHANGE_LABELS, ORIGIN_LABELS, PERMIT_SHORT, STATUS_LABELS, fmtDate } from '../lib/labels';
import { FINISHED } from '../lib/stats';
import { useViewer } from '../viewer';

export default function History() {
  const { viewer } = useViewer();
  const [cases, setCases] = useState<Case[] | null>(null);
  const [status, setStatus] = useState<CaseStatus | ''>('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setCases(null);
    setError(null);
    listAllCases()
      .then(
        (all) =>
          !cancelled &&
          setCases(
            all.filter((c) => FINISHED.includes(c.status)).sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
          ),
      )
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [viewer]);

  const shown = (cases ?? []).filter((c) => !status || c.status === status);

  return (
    <>
      <h1>Historical cases</h1>
      <div className="buttons no-print">
        <button disabled={!shown?.length} onClick={() => downloadCsv('history.csv', shown)}>
          Export report (CSV)
        </button>
      </div>
      <form className="card filters" onSubmit={(e) => e.preventDefault()}>
        <label>
          Outcome
          <select value={status} onChange={(e) => setStatus(e.target.value as CaseStatus | '')}>
            <option value="">All finished cases</option>
            {FINISHED.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </label>
      </form>
      {error && (
        <p className="error" role="alert">
          Could not load the history: {error}
        </p>
      )}
      {!cases && !error && <p role="status">Loading history…</p>}
      {cases && (
        <div className="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>Last updated</th>
                <th>Case</th>
                <th>Change</th>
                <th>Origin</th>
                <th>Permit status</th>
                <th>Outcome</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.id}>
                  <td>{fmtDate(c.updated_at)}</td>
                  <td className="caseid">
                    <Link to={`/cases/${c.id}`} title={c.id}>
                      {c.id.slice(0, 9)}
                    </Link>
                  </td>
                  <td>{c.change_type ? CHANGE_LABELS[c.change_type] : 'Unknown'}</td>
                  <td>{ORIGIN_LABELS[c.origin_category]}</td>
                  <td>{PERMIT_SHORT[c.permit.status]}</td>
                  <td>
                    <StatusPill status={c.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {shown.length === 0 && (
            <p className="empty">
              No finished cases yet. A case appears here once its change is confirmed or dismissed.
            </p>
          )}
        </div>
      )}
    </>
  );
}
