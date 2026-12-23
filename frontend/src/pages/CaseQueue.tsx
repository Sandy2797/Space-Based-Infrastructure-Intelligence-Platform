import { downloadCsv } from '../lib/csv';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { listAllCases, listCases, listReviewers } from '../api/client';
import { isOpen } from '../lib/stats';
import { useViewer } from '../viewer';
import type { Case, CaseFilters, OriginCategory, PermitStatus, Reviewer } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { OverviewMap } from '../components/Maps';
import { ACTION_LABELS, ORIGIN_LABELS, PERMIT_SHORT, QUALITY_LABELS, STATUS_LABELS } from '../lib/labels';
import type { CaseStatus, Band } from '../api/types';

function evidenceLabel(c: Case): string {
  if (c.recommendation.status !== 'ready_for_review') return 'Unknown';
  const e = c.recommendation.factors.E;
  if (e == null) return 'Unknown';
  return e >= 0.7 ? 'Strong' : e >= 0.4 ? QUALITY_LABELS.fair : QUALITY_LABELS.poor;
}

export default function CaseQueue() {
  const [params, setParams] = useSearchParams();
  const openOnly = params.get('open') === '1';
  const [filters, setFilters] = useState<CaseFilters>(() => {
    const initial = Object.fromEntries(params);
    delete initial.open;
    return initial as CaseFilters;
  });
  const [cases, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [reviewers, setReviewers] = useState<Reviewer[]>([]);
  const { viewer } = useViewer();
  const isReviewer = viewer.role === 'reviewer';
  const navigate = useNavigate();
  const open = useCallback((id: string) => navigate(`/cases/${id}`), [navigate]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const load = openOnly
      ? listAllCases(filters).then((all) => {
          const items = all.filter(isOpen);
          return { items, total: items.length };
        })
      : listCases(filters);
    load
      .then((p) => !cancelled && (setCases(p.items), setTotal(p.total), setError(null)))
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [filters, viewer, openOnly]);

  // Only admins may list reviewers; others just get the "Unassigned" option.
  useEffect(() => {
    if (viewer.role !== 'admin') return setReviewers([]);
    listReviewers()
      .then(setReviewers)
      .catch(() => setReviewers([]));
  }, [viewer]);

  const set = <K extends keyof CaseFilters>(key: K, value: string) =>
    setFilters((f) => ({ ...f, [key]: value || undefined }));

  return (
    <>
      <h1>{isReviewer ? 'My cases' : 'Case queue'}</h1>
      <div className="buttons no-print">
        <button disabled={!cases?.length} onClick={() => downloadCsv('case-queue.csv', cases)}>
          Export report (CSV)
        </button>
      </div>
      {openOnly && (
        <p className="small">
          Showing open cases only.{' '}
          <button className="link" onClick={() => setParams({})}>
            Show all cases
          </button>
        </p>
      )}
      {isReviewer && <p className="muted small">Showing only the cases assigned to you.</p>}
      <form className="card filters" onSubmit={(e) => e.preventDefault()}>
        <label>
          Case status
          <select value={filters.status ?? ''} onChange={(e) => set('status', e.target.value as CaseStatus)}>
            <option value="">All statuses</option>
            {(Object.keys(STATUS_LABELS) as CaseStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select value={filters.band ?? ''} onChange={(e) => set('band', e.target.value as Band)}>
            <option value="">All bands</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </label>
        <label>
          Origin
          <select
            value={filters.origin_category ?? ''}
            onChange={(e) => set('origin_category', e.target.value as OriginCategory)}
          >
            <option value="">All origins</option>
            {(Object.keys(ORIGIN_LABELS) as OriginCategory[]).map((o) => (
              <option key={o} value={o}>
                {ORIGIN_LABELS[o]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Permit status
          <select
            value={filters.permit_status ?? ''}
            onChange={(e) => set('permit_status', e.target.value as PermitStatus)}
          >
            <option value="">All</option>
            {(Object.keys(PERMIT_SHORT) as PermitStatus[]).map((p) => (
              <option key={p} value={p}>
                {PERMIT_SHORT[p]}
              </option>
            ))}
          </select>
        </label>
        {!isReviewer && (
          <label>
            Assignment
            <select value={filters.assigned_to ?? ''} onChange={(e) => set('assigned_to', e.target.value)}>
              <option value="">All cases</option>
              <option value="unassigned">Unassigned</option>
              {reviewers.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name ?? r.id}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="grow">
          Search
          <input
            type="search"
            placeholder="Case id"
            value={filters.q ?? ''}
            onChange={(e) => set('q', e.target.value)}
          />
        </label>
      </form>

      {error && (
        <p className="error" role="alert">
          Could not load cases: {error}
        </p>
      )}

      {total > cases.length && (
        <p className="muted small">
          Showing the first {cases.length} of {total} cases.
        </p>
      )}

      <div className="split">
        <div className="card table-wrap stack">
          <table>
            <thead>
              <tr>
                <th>Priority</th>
                <th>Case</th>
                <th>Origin</th>
                <th>Evidence</th>
                <th>Permit status</th>
                <th>Recommended next step</th>
                <th>Assigned to</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c, i) => (
                <tr key={c.id} onClick={() => open(c.id)} className="clickable">
                  <td data-label="Priority">
                    {c.recommendation.status === 'ready_for_review' ? (
                      <BandPill band={c.recommendation.priority.band} score={c.recommendation.priority.score} />
                    ) : (
                      <span className="pill neutral">Not ranked</span>
                    )}
                  </td>
                  <td data-label="Case" className="caseid">
                    <Link to={`/cases/${c.id}`} title={c.id}>
                      {i + 1} · {c.id.slice(0, 9)}
                      {c.id.length > 9 && '…'}
                    </Link>
                  </td>
                  <td data-label="Origin">{ORIGIN_LABELS[c.origin_category]}</td>
                  <td data-label="Evidence">{evidenceLabel(c)}</td>
                  <td data-label="Permit">{PERMIT_SHORT[c.permit.status]}</td>
                  <td data-label="Next step">
                    {c.recommendation.status === 'ready_for_review' ? (
                      <>
                        {ACTION_LABELS[c.recommendation.ranked_actions[0].action]}
                        {c.recommendation.close_call && <span className="muted"> (close call)</span>}
                      </>
                    ) : (
                      'Needs more information'
                    )}
                  </td>
                  <td data-label="Assigned to">
                    {c.assigned_reviewer?.name ??
                      (c.assignment_status === 'assigned' ? 'Assigned' : <span className="muted">Unassigned</span>)}
                  </td>
                  <td data-label="Status">
                    <StatusPill status={c.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && cases.length === 0 && !error && (
            <p className="empty">
              {isReviewer
                ? 'No cases are assigned to you right now.'
                : Object.values(filters).some(Boolean)
                  ? 'No cases match these filters. Clear a filter to see more.'
                  : viewer.role === 'analyst'
                    ? 'No cases to show. Analysts only see monitoring areas an admin has granted them.'
                    : 'There are no cases yet.'}
            </p>
          )}
          {loading && (
            <p className="empty" role="status">
              Loading cases…
            </p>
          )}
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
