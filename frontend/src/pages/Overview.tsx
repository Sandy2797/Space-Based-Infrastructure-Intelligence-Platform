import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listAllCases } from '../api/client';
import type { Case } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { ACTION_LABELS, BAND_LABELS, CHANGE_LABELS, PERMIT_SHORT, STATUS_LABELS } from '../lib/labels';
import { FINISHED, bandOf, countBy, isOpen, scoreOf } from '../lib/stats';
import { useViewer } from '../viewer';

import './overview.css';

const icons: Record<string, string> = {
  'Open cases': 'M3 5h7l2 3h9v12H3zM3 11h18',
  'High priority': 'M12 3L2 21H22ZM12 10v4m0 3v.3',
  'Need more information': 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 3q-1 .5-1 2m0 3v.2',
  Unassigned: 'M15 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M3 21a8 7 0 0 1 13-5m1 2h5',
  Finished: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
};
const colors = ['#067f86', '#295bab', '#b16c07', '#8756ac', '#52637d', '#b63e50', '#46796e'];
function Breakdown({
  title,
  rows,
  ring = false,
}: {
  title: string;
  rows: [string, number, string?][];
  ring?: boolean;
}) {
  const total = rows.reduce((sum, row) => sum + row[1], 0);
  const stops = rows.map(([, n], i) => {
    const start = rows.slice(0, i).reduce((sum, r) => sum + r[1], 0);
    return colors[i % colors.length] + ' ' + (start / total) * 100 + '% ' + ((start + n) / total) * 100 + '%';
  });
  return (
    <section className="ov-box">
      <h2>{title}</h2>
      <div className={ring ? 'ov-split' : ''}>
        {ring && (
          <div className="ov-ring" style={{ background: 'conic-gradient(' + stops.join(',') + ')' }}>
            <span>
              <b>{total}</b>
              {total === 1 ? 'case' : 'cases'}
            </span>
          </div>
        )}
        <div className="ov-bars">
          {rows.map(([label, n, color], i) => (
            <div key={label}>
              <div className="ov-line">
                {ring && <i style={{ background: colors[i % colors.length] }} />}
                <span>{label}</span>
                <strong>{n}</strong>
              </div>
              {!ring && (
                <div className="ov-track">
                  <div style={{ width: (n / total) * 100 + '%', background: color ?? colors[i % colors.length] }} />
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default function Overview() {
  const { viewer } = useViewer();
  const [attempt, setAttempt] = useState(0);
  const [cases, setCases] = useState<Case[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setCases(null);
    setError(null);
    listAllCases()
      .then((c) => !cancelled && setCases(c))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [viewer, attempt]);

  if (error)
    return (
      <p className="error" role="alert">
        Could not load the overview. {error} <button onClick={() => setAttempt((n) => n + 1)}>Try again</button>
      </p>
    );
  if (!cases)
    return (
      <p className="sb-loading" role="status">
        Loading overview…
      </p>
    );

  const open = cases.filter(isOpen);
  const confidenceCount = open.filter(c => c.confidence != null).length;
  const forecasts = open.filter(c => c.forecast != null);
  const forecastUnknown = open.filter(c => c.forecast === undefined).length;
  const bands = countBy(open, bandOf);
  const permits = countBy(open, (c) => c.permit.status);
  const statuses = countBy(cases, (c) => c.status);
  const tiles: [string, number, string][] = [
    ['Open cases', open.length, '/cases?open=1'],
    ['High priority', bands.high ?? 0, '/cases?open=1&band=high'],
    [
      'Need more information',
      open.filter((c) => c.status === 'needs_more_information').length,
      '/cases?status=needs_more_information',
    ],
    ['Finished', cases.filter((c) => FINISHED.includes(c.status)).length, '/history'],
  ];
  if (viewer.role !== 'reviewer')
    tiles.splice(3, 0, [
      'Unassigned',
      open.filter((c) => c.assignment_status === 'unassigned').length,
      '/cases?open=1&assigned_to=unassigned',
    ]);
  const top = [...open].sort((a, b) => scoreOf(b) - scoreOf(a)).slice(0, 5);

  const urgent = open.filter((c) => bandOf(c) === 'high' || c.permit.status === 'mismatch');

  const reviewer = viewer.role === 'reviewer';
  const recent = [...cases].sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at)).slice(0, 5);
  const statusChart = cases.length > 0 && (
    <Breakdown
      ring
      title="All cases by status"
      rows={Object.entries(statuses).map(([s, n]) => [STATUS_LABELS[s as Case['status']], n ?? 0])}
    />
  );
  return (
    <div className="ov">
      <div className="ov-heading">
        <div>
          <h1>Overview</h1>
          <p>{reviewer ? 'Cases assigned to you' : 'All cases you can access'}</p>
        </div>
        <Link className="ov-action" to={open.length ? '/cases?open=1' : '/history'}>
          {open.length ? 'View open cases' : 'View history'} <span aria-hidden="true">→</span>
        </Link>
      </div>
      {urgent.length > 0 && (
        <section className="card alerts" aria-label="Alerts">
          <h2>
            {urgent.length} case{urgent.length === 1 ? ' needs' : 's need'} attention
          </h2>
          <p className="alert-list">
            {urgent.map((c) => (
              <span key={c.id}>
                <Link to={`/cases/${c.id}`}>{c.id.slice(0, 9).replace(/-$/, '')}</Link>{' '}
                {[
                  bandOf(c) === 'high' && 'high priority',
                  c.permit.status === 'mismatch' && 'permit mismatch to review',
                ]
                  .filter(Boolean)
                  .join(', ')}
              </span>
            ))}
          </p>
        </section>
      )}
      <div className="ov-metrics">
        {tiles.map(([label, n, to]) => (
          <Link className="ov-box ov-tile" key={label} to={to} data-label={label}>
            <svg
              viewBox="0 0 24 24"
              width="40"
              height="40"
              stroke="currentColor"
              strokeWidth="1.8"
              fill="none"
              strokeLinejoin="round"
              strokeLinecap="round"
              aria-hidden="true"
            >
              <path d={icons[label]} />
            </svg>
            <b>{n}</b>
            <span>{label}</span>
          </Link>
        ))}
      </div>
      {open.length > 0 && (
        <section className="ov-box ov-evidence" aria-label="Evidence for open cases">
          <h2>Evidence for open cases</h2>
          <dl>
            <div><dt>Confidence reported</dt><dd>{confidenceCount} of {open.length}</dd></div>
            <div><dt>Forecast supplied</dt><dd>{forecastUnknown === open.length
              ? 'Unknown' : forecasts.length + ' of ' + (open.length - forecastUnknown) + ' known'}</dd></div>
            <div><dt>Forecast model identified</dt><dd>{forecasts.length
              ? forecasts.filter(c => c.forecast?.model_version?.trim()).length + ' of ' + forecasts.length
              : forecastUnknown ? 'Unknown' : 'No forecasts to check'}</dd></div>
          </dl>
          {forecastUnknown > 0 && <p>Forecast availability is unknown for {forecastUnknown} of these cases.</p>}
          {confidenceCount < open.length && <p>Review cases with missing confidence before ranking them.</p>}
        </section>
      )}
      {open.length === 0 ? (
        <div className="ov-quiet">
          {statusChart}
          <section className="ov-box">
            <h2>{reviewer ? 'No open cases assigned to you' : 'No open cases'}</h2>
            {cases.length ? (
              <>
                <p>Recently updated cases</p>
                {recent.map((c) => (
                  <div className="ov-recent" key={c.id}>
                    <Link to={'/cases/' + c.id}>{c.id.slice(0, 9).replace(/-$/, '')}</Link>
                    <span>{new Date(c.updated_at).toLocaleDateString()}</span>
                    <StatusPill status={c.status} />
                  </div>
                ))}
              </>
            ) : (
              <p>
                {reviewer
                  ? 'New assignments will appear here.'
                  : 'Priority and permit summaries will appear when cases are available.'}
              </p>
            )}
          </section>
        </div>
      ) : (
        <>
          <div className="ov-charts">
            <Breakdown
              title="Open cases by priority"
              rows={(['high', 'medium', 'low', 'none'] as const)
                .filter((b) => bands[b])
                .map((b) => [
                  b === 'none' ? 'Not ranked' : BAND_LABELS[b],
                  bands[b] ?? 0,
                  { high: '#c43e4c', medium: '#cf860c', low: '#138366', none: '#667891' }[b],
                ])}
            />
            {statusChart}
            <Breakdown
              title="Open cases by permit status"
              rows={Object.entries(permits).map(([s, n]) => [PERMIT_SHORT[s as Case['permit']['status']], n ?? 0])}
            />
          </div>
          <section className="ov-box">
            <h2>Highest priority open cases</h2>
            <ul className="rows">
              {top.map((c) => (
                <li key={c.id}>
                  {c.recommendation.status === 'ready_for_review' ? (
                    <BandPill band={c.recommendation.priority.band} score={c.recommendation.priority.score} />
                  ) : (
                    <span className="pill neutral">Not ranked</span>
                  )}
                  <Link to={`/cases/${c.id}`}>
                    {c.change_type ? CHANGE_LABELS[c.change_type] : 'Change'} · {c.id.slice(0, 9).replace(/-$/, '')}
                  </Link>
                  <span>
                    {c.recommendation.status === 'ready_for_review' && c.recommendation.ranked_actions.length > 0
                      ? ACTION_LABELS[c.recommendation.ranked_actions[0].action]
                      : 'Needs more information'}
                  </span>
                  <StatusPill status={c.status} />
                </li>
              ))}
            </ul>
          </section>
        </>
      )}{' '}
    </div>
  );
}
