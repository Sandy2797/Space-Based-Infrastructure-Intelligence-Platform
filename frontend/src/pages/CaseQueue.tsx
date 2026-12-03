import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { listCases } from '../api/client';
import type { Case, CaseFilters, OriginCategory, PermitStatus } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { OverviewMap } from '../components/Maps';
import { ACTION_LABELS, ORIGIN_LABELS, PERMIT_SHORT, QUALITY_LABELS, STATUS_LABELS } from '../lib/labels';
import type { CaseStatus, Band } from '../api/types';

function evidenceLabel(c: Case): string {
  if (c.recommendation.status !== 'ready_for_review') return 'Unknown';
  const e = c.recommendation.factors.E;
  return e >= 0.7 ? 'Strong' : e >= 0.4 ? QUALITY_LABELS.fair : QUALITY_LABELS.poor;
}

export default function CaseQueue() {
  const [filters, setFilters] = useState<CaseFilters>({});
  const [cases, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const open = useCallback((id: string) => navigate(`/cases/${id}`), [navigate]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    listCases(filters)
      .then((p) => !cancelled && (setCases(p.items), setError(null)))
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [filters]);

  const set = <K extends keyof CaseFilters>(key: K, value: string) =>
    setFilters((f) => ({ ...f, [key]: value || undefined }));

  return (
    <>
      <h1>Case queue</h1>
      <form className="card filters" onSubmit={(e) => e.preventDefault()}>
        <label>Case status
          <select value={filters.status ?? ''} onChange={(e) => set('status', e.target.value as CaseStatus)}>
            <option value="">All statuses</option>
            {(Object.keys(STATUS_LABELS) as CaseStatus[]).map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
          </select>
        </label>
        <label>Priority
          <select value={filters.band ?? ''} onChange={(e) => set('band', e.target.value as Band)}>
            <option value="">All bands</option>
            <option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
          </select>
        </label>
        <label>Origin
          <select value={filters.origin_category ?? ''} onChange={(e) => set('origin_category', e.target.value as OriginCategory)}>
            <option value="">All origins</option>
            {(Object.keys(ORIGIN_LABELS) as OriginCategory[]).map((o) => <option key={o} value={o}>{ORIGIN_LABELS[o]}</option>)}
          </select>
        </label>
        <label>Permit status
          <select value={filters.permit_status ?? ''} onChange={(e) => set('permit_status', e.target.value as PermitStatus)}>
            <option value="">All</option>
            {(Object.keys(PERMIT_SHORT) as PermitStatus[]).map((p) => <option key={p} value={p}>{PERMIT_SHORT[p]}</option>)}
          </select>
        </label>
        <label className="grow">Search
          <input type="search" placeholder="Case id" value={filters.q ?? ''} onChange={(e) => set('q', e.target.value)} />
        </label>
      </form>

      {error && <p className="error" role="alert">Could not load cases: {error}</p>}

      <div className="split">
        <div className="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>Priority</th><th>Case</th><th>Origin</th><th>Evidence</th>
                <th>Permit status</th><th>Recommended next step</th><th>Status</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c, i) => (
                <tr key={c.id} onClick={() => open(c.id)} className="clickable">
                  <td>
                    {c.recommendation.status === 'ready_for_review'
                      ? <BandPill band={c.recommendation.priority.band} score={c.recommendation.priority.score} />
                      : <span className="pill neutral">Not ranked</span>}
                  </td>
                  <td><Link to={`/cases/${c.id}`}>{i + 1} · {c.id}</Link></td>
                  <td>{ORIGIN_LABELS[c.origin_category]}</td>
                  <td>{evidenceLabel(c)}</td>
                  <td>{PERMIT_SHORT[c.permit.status]}</td>
                  <td>
                    {c.recommendation.status === 'ready_for_review'
                      ? <>{ACTION_LABELS[c.recommendation.ranked_actions[0].action]}{c.recommendation.close_call && <span className="muted"> (close call)</span>}</>
                      : 'Needs more information'}
                  </td>
                  <td><StatusPill status={c.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && cases.length === 0 && !error && (
            <p className="empty">No cases match these filters. Clear a filter to see more.</p>
          )}
          {loading && <p className="empty" role="status">Loading cases…</p>}
        </div>
        <div className="card side">
          <h2>Map overview</h2>
          <OverviewMap cases={cases} onSelect={open} />
          <p className="muted small">Numbers match the table. Select a marker or a row to open the case.</p>
        </div>
      </div>
    </>
  );
}
