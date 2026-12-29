import { useEffect, useState } from 'react';
import { flushSync } from 'react-dom';
import { Link } from 'react-router-dom';
import { listAllCases, USE_MOCK } from '../api/client';
import type { Case, CaseStatus } from '../api/types';
import { downloadCsv } from '../lib/csv';
import { CHANGE_LABELS, ORIGIN_LABELS, PERMIT_SHORT, STATUS_LABELS, fmtDate, BAND_LABELS } from '../lib/labels';
import { FINISHED, bandOf, countBy } from '../lib/stats';
import { useViewer } from '../viewer';
import logo from '../assets/Logo.webp';
import './history.css';

const pageSize = 10;
const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
function localDay(iso: string) {
  const date = new Date(iso);
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-');
}
const initial = { query: '', outcome: '' as CaseStatus | '', from: '', to: '', order: 'newest' };
export default function History() {
  const { viewer } = useViewer();
  return <Reports key={JSON.stringify([viewer.id, viewer.role])} reviewer={viewer.role === 'reviewer'} />;
}
function Reports({ reviewer }: { reviewer: boolean }) {
  const [cases, setCases] = useState<Case[] | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [filters, setFilters] = useState(initial);
  const [page, setPage] = useState(0);
  const [printed, setPrinted] = useState('');
  useEffect(() => {
    let cancelled = false;
    listAllCases()
      .then((all) => {
        if (!cancelled) setCases(all.filter((c) => FINISHED.includes(c.status)));
      })
      .catch((e: Error) => {
        if (!cancelled) setError(e.message || 'Please try again.');
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);
  useEffect(() => {
    function before() {
      flushSync(() => setPrinted(new Date().toISOString()));
    }
    function after() {
      setPrinted('');
    }
    window.addEventListener('beforeprint', before);
    window.addEventListener('afterprint', after);
    return () => {
      window.removeEventListener('beforeprint', before);
      window.removeEventListener('afterprint', after);
    };
  }, []);
  function change(patch: Partial<typeof initial>) {
    setPage(0);
    setFilters((old) => ({ ...old, ...patch }));
  }
  const { from, to, query, outcome, order } = filters;
  const invalid = Boolean(from && to && from > to);
  const matches = invalid
    ? []
    : (cases ?? [])
        .filter((c) => {
          const date = localDay(c.updated_at);
          return (
            (!from || date >= from) &&
            (!to || date <= to) &&
            c.id.toLowerCase().includes(query.trim().toLowerCase()) &&
            (!outcome || c.status === outcome)
          );
        })
        .sort(
          (a, b) =>
            (Date.parse(b.updated_at) - Date.parse(a.updated_at)) * (order === 'newest' ? 1 : -1) ||
            a.id.localeCompare(b.id),
        );
  const counts = countBy(matches, (c) => c.status);
  const start = page * pageSize;
  const visible = printed ? matches : matches.slice(start, start + pageSize);
  const summary = matches.length === 1 ? '1 case' : matches.length + ' cases';
  return (
    <article className="hrp">
      <div className="hrp-print">
        <div className="hrp-logo">
          <img src={logo} alt="Space-Based Infrastructure Intelligence Platform" />
        </div>
        <strong>
          {USE_MOCK ? 'Sample data · ' : ''}Generated {printed && fmtDate(printed)} ({zone})
        </strong>
      </div>
      <header>
        <div>
          <h1>History and reports</h1>
          <p>{reviewer ? 'Finished cases assigned to you' : 'Finished cases you can access'}</p>
        </div>
        <div className="hrp-buttons no-print">
          <button disabled={!matches.length} onClick={() => window.print()}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M6 8V3h12v5M6 18H2V8h20v10h-4M6 14h12v7H6zM17 11h2" />
            </svg>
            Print or save PDF
          </button>
          <button
            className="hrp-export"
            disabled={!matches.length}
            onClick={() => downloadCsv(USE_MOCK ? 'sample-history.csv' : 'history.csv', matches)}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6" />
            </svg>
            Export report (CSV)
          </button>
        </div>
      </header>
      <div className="hrp-print">
        {outcome ? STATUS_LABELS[outcome] : 'All finished outcomes'} ·{' '}
        {from && to
          ? 'Updated ' + from + ' to ' + to
          : from
            ? 'Updated from ' + from
            : to
              ? 'Updated through ' + to
              : 'All update dates'}{' '}
        · {order === 'newest' ? 'Newest first' : 'Oldest first'}
        {query.trim() && ' · Case ID contains ' + query.trim()}
      </div>
      <form className="no-print" onSubmit={(e) => e.preventDefault()}>
        <label>
          Case ID
          <input
            type="search"
            placeholder="Search by case ID"
            value={query}
            onChange={(e) => change({ query: e.target.value })}
          />
        </label>
        <label>
          Outcome
          <select value={outcome} onChange={(e) => change({ outcome: e.target.value as CaseStatus | '' })}>
            <option value="">All finished cases</option>
            {FINISHED.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Updated from
          <input type="date" value={from} onChange={(e) => change({ from: e.target.value })} />
        </label>
        <label>
          Updated to
          <input type="date" value={to} onChange={(e) => change({ to: e.target.value })} />
        </label>
        <button type="button" onClick={() => change(initial)}>
          Clear filters
        </button>
      </form>
      {error ? (
        <p role="alert">
          Could not load history. {error}{' '}
          <button
            onClick={() => {
              setError('');
              setAttempt((n) => n + 1);
            }}
          >
            Try again
          </button>
        </p>
      ) : !cases ? (
        <p className="sb-loading" role="status">Loading history…</p>
      ) : invalid ? (
        <p role="alert">The start date must be on or before the end date.</p>
      ) : (
        <section>
          <div className="hrp-summary">
            <h2 aria-live="polite">{summary}</h2>
            {FINISHED.map((s) => (
              <span key={s} data-result={s}>
                {STATUS_LABELS[s]} <b>{counts[s] ?? 0}</b>
              </span>
            ))}
            <label className="no-print">
              Sort by
              <select value={order} onChange={(e) => change({ order: e.target.value })}>
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
              </select>
            </label>
          </div>
          {!matches.length ? (
            <div className="hrp-empty">
              {cases.length ? 'No finished cases match these filters.' : 'No finished cases yet.'}
            </div>
          ) : (
            <table aria-label="Finished cases">
              <thead>
                <tr>
                  {['Case', 'Last updated', 'Change', 'Origin', 'Priority', 'Permit status', 'Reviewer', 'Outcome'].map(
                    (t) => (
                      <th scope="col" key={t}>
                        {t}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {visible.map((c) => {
                  const band = bandOf(c);
                  return (
                    <tr key={c.id}>
                      <td data-label="Case">
                        <Link title={c.id} to={'/cases/' + c.id}>
                          {printed ? c.id : c.id.slice(0, 9).replace(/-$/, '')}
                        </Link>
                      </td>
                      <td data-label="Last updated">
                        <time dateTime={c.updated_at}>{fmtDate(c.updated_at)}</time>
                      </td>
                      <td data-label="Change">{c.change_type ? CHANGE_LABELS[c.change_type] : 'Unknown'}</td>
                      <td data-label="Origin">{ORIGIN_LABELS[c.origin_category]}</td>
                      <td data-label="Priority">{band === 'none' ? 'Not ranked' : BAND_LABELS[band]}</td>
                      <td data-label="Permit status">{PERMIT_SHORT[c.permit.status]}</td>
                      <td data-label="Reviewer">
                        {c.assigned_reviewer?.name ?? (c.assignment_status === 'assigned' ? 'Assigned' : 'Unassigned')}
                      </td>
                      <td data-label="Outcome">
                        <span data-result={c.status}>{STATUS_LABELS[c.status]}</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          {matches.length > 0 && (
            <footer className="no-print">
              <p>
                Times shown in {zone}.{' '}
                {matches.length === 1
                  ? 'Reports include this case.'
                  : `Reports include all ${matches.length} matching cases.`}
              </p>
              {matches.length > pageSize && (
                <div className="hrp-buttons">
                  <button disabled={!page} onClick={() => setPage(page - 1)}>
                    Previous
                  </button>
                  <span>
                    {start + 1}–{start + visible.length} of {matches.length}
                  </span>
                  <button disabled={start + visible.length >= matches.length} onClick={() => setPage(page + 1)}>
                    Next
                  </button>
                </div>
              )}
            </footer>
          )}
        </section>
      )}
    </article>
  );
}
