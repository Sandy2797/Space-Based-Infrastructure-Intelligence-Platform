import './caseQueue.css';
import { downloadCsv } from '../lib/csv';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { listAllCases, listReviewers } from '../api/client';
import { isOpen, scoreOf } from '../lib/stats';
import { useViewer } from '../viewer';
import type { Case, CaseFilters, OriginCategory, PermitStatus, Reviewer } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { OverviewMap } from '../components/Maps';
import { ACTION_LABELS, ORIGIN_LABELS, PERMIT_SHORT, evidenceStrength, STATUS_LABELS } from '../lib/labels';
import type { CaseStatus, Band } from '../api/types';

export default function CaseQueue() {
  const [params, setParams] = useSearchParams();
  const openOnly = params.get('open') === '1';
  const [filters, setFilters] = useState<CaseFilters>(() => {
    const allowed = ['status', 'band', 'origin_category', 'permit_status', 'assigned_to', 'q'];
    const initial = Object.fromEntries([...params].filter(([key]) => allowed.includes(key)));
    return initial as CaseFilters;
  });
  const [loaded, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sort, setSort] = useState('default');
  const [page, setPage] = useState(0);
  const [showMap, setShowMap] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [retry, setRetry] = useState(0);
  const active = Object.values(filters).filter(Boolean).length + Number(openOnly);
  const cases = loading || error ? [] : [...loaded];
  if (sort === 'priority') cases.sort((a, b) => scoreOf(b) - scoreOf(a));
  if (sort === 'updated') cases.sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at));
  const start = page * 10;
  const visible = cases.slice(start, start + 10);
  function clear() {
    setFilters({});
    setPage(0);
    if (params.size) setParams({});
  }

  const [reviewers, setReviewers] = useState<Reviewer[]>([]);
  const { viewer } = useViewer();
  const isReviewer = viewer.role === 'reviewer';
  const navigate = useNavigate();
  const open = useCallback((id: string) => navigate(`/cases/${id}`), [navigate]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setPage(0);
    listAllCases(filters)
      .then((items) => {
        if (!cancelled) setCases(openOnly ? items.filter(isOpen) : items);
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [filters, viewer, openOnly, retry]);

  // Only admins may list reviewers; others just get the "Unassigned" option.
  useEffect(() => {
    if (viewer.role !== 'admin') return setReviewers([]);
    let cancelled = false;
    listReviewers()
      .then((rows) => {
        if (!cancelled) setReviewers(rows);
      })
      .catch(() => {
        if (!cancelled) setReviewers([]);
      });
    return () => {
      cancelled = true;
    };
  }, [viewer]);

  const set = <K extends keyof CaseFilters>(key: K, value: string) =>
    setFilters((f) => ({ ...f, [key]: value || undefined }));

  return (
    <div className="cq">
      <div className="cq-head">
        <div>
          <h1>{isReviewer ? 'My cases' : 'Case queue'}</h1>
          <p>
            {isReviewer ? 'Showing only the cases assigned to you.' : 'Review priorities, evidence and assignments.'}
          </p>
        </div>
        <button
          className="cq-export no-print"
          disabled={!cases.length}
          onClick={() => downloadCsv('case-queue.csv', cases)}
        >
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6" />
          </svg>
          Export report (CSV)
        </button>
      </div>
      <form className="cq-filters no-print" onSubmit={(e) => e.preventDefault()}>
        <div className="cq-tools">
          <label className="cq-search">
            <span>Search</span>
            <input
              type="search"
              placeholder="Search by case ID"
              value={filters.q ?? ''}
              onChange={(e) => set('q', e.target.value)}
            />
          </label>
          <button
            type="button"
            className="cq-toggle"
            aria-expanded={expanded}
            aria-controls="cq-options"
            onClick={() => setExpanded(!expanded)}
          >
            Filters {expanded ? '−' : '+'}
          </button>
          <button type="button" className="cq-clear" onClick={clear} disabled={!active}>
            Clear filters{active > 0 && ' (' + active + ')'}
          </button>
        </div>
        <div className="cq-options" id="cq-options" data-expanded={expanded}>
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
        </div>
        {openOnly && (
          <p>
            Showing open cases only.{' '}
            <button className="link" type="button" onClick={clear}>
              Show all cases
            </button>
          </p>
        )}
      </form>
      {error && (
        <p role="alert">
          Could not load cases: {error} <button onClick={() => setRetry(retry + 1)}>Try again</button>
        </p>
      )}
      {!error && (
        <section className="cq-results">
          <div className="cq-tools">
            <h2 aria-live="polite">
              {loading ? 'Cases' : cases.length + ' ' + (cases.length === 1 ? 'case' : 'cases')}
            </h2>
            <label className="cq-sort">
              Sort by
              <select
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setPage(0);
                }}
              >
                <option value="default">Default order</option>
                <option value="priority">Highest priority</option>
                <option value="updated">Recently updated</option>
              </select>
            </label>
            <button type="button" aria-pressed={showMap} onClick={() => setShowMap(!showMap)}>
              {showMap ? 'Hide map' : 'Show map'}
            </button>
          </div>
          {showMap && visible.length > 0 && (
            <div className="cq-map">
              <OverviewMap cases={visible} onSelect={open} />
              <p>Markers show this page. Select a marker to open a case.</p>
            </div>
          )}
          {visible.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Priority</th>
                  <th>Case</th>
                  <th>Origin</th>
                  <th>Calculated evidence strength</th>
                  <th>Permit status</th>
                  <th>Recommended next step</th>
                  <th>Assigned to</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((c, i) => (
                  <tr
                    key={c.id}
                    onClick={(e) => {
                      if (!(e.target as HTMLElement).closest('a')) open(c.id);
                    }}
                    className="clickable"
                  >
                    <td data-label="Priority">
                      {c.recommendation.status === 'ready_for_review' ? (
                        <BandPill band={c.recommendation.priority.band} score={c.recommendation.priority.score} />
                      ) : (
                        <span className="pill neutral">Not ranked</span>
                      )}
                    </td>
                    <td data-label="Case" className="caseid">
                      <Link to={`/cases/${c.id}`} title={c.id}>
                        {i + 1} · {c.id.slice(0, 9).replace(/-$/, '')}
                      </Link>
                    </td>
                    <td data-label="Origin">{ORIGIN_LABELS[c.origin_category]}</td>
                    <td data-label="Calculated strength">{evidenceStrength(c)}</td>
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
                    <td data-label="Status" data-state={c.status}>
                      <StatusPill status={c.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {!loading && cases.length === 0 && !error && (
            <p className="empty">
              {openOnly || Object.values(filters).some(Boolean)
                ? 'No cases match these filters.'
                : isReviewer
                  ? 'No cases are assigned to you right now.'
                  : viewer.role === 'analyst'
                    ? 'No cases to show. Analysts only see monitoring areas an admin has granted them.'
                    : 'There are no cases yet.'}
            </p>
          )}
          {loading && (
            <p className="empty sb-loading" role="status">
              Loading cases…
            </p>
          )}
          {cases.length > 10 && (
            <div className="cq-pages">
              <button disabled={!page} onClick={() => setPage(page - 1)}>
                Previous
              </button>
              <span>
                {start + 1}–{start + visible.length} of {cases.length}
              </span>
              <button disabled={start + 10 >= cases.length} onClick={() => setPage(page + 1)}>
                Next
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
