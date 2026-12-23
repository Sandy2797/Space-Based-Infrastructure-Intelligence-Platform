import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listAllCases } from '../api/client';
import type { Case } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { ACTION_LABELS, BAND_LABELS, CHANGE_LABELS, PERMIT_SHORT, STATUS_LABELS } from '../lib/labels';
import { FINISHED, bandOf, countBy, isOpen, scoreOf } from '../lib/stats';
import { useViewer } from '../viewer';

function Breakdown({ title, rows }: { title: string; rows: [string, number][] }) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return (
    <section className="card">
      <h2>{title}</h2>
      {rows.length === 0 && <p className="muted">Nothing to show.</p>}
      {rows.map(([label, n]) => (
        <div className="bar-row" key={label}>
          <span>{label}</span>
          <span className="bar">
            <span style={{ width: `${(n / max) * 100}%` }} />
          </span>
          <strong>{n}</strong>
        </div>
      ))}
    </section>
  );
}

export default function Overview() {
  const { viewer } = useViewer();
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
  }, [viewer]);

  if (error)
    return (
      <p className="error" role="alert">
        Could not load the overview: {error}
      </p>
    );
  if (!cases) return <p role="status">Loading overview…</p>;

  const open = cases.filter(isOpen);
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

  return (
    <>
      <h1>Overview</h1>
      {urgent.length > 0 && (
        <section className="card alerts" aria-label="Alerts">
          <h2>
            {urgent.length} case{urgent.length === 1 ? ' needs' : 's need'} attention
          </h2>
          <p className="alert-list">
            {urgent.map((c) => (
              <span key={c.id}>
                <Link to={`/cases/${c.id}`}>{c.id.slice(0, 9)}</Link>{' '}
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
      <div className="tiles">
        {tiles.map(([label, n, to]) => (
          <Link className="card tile" to={to} key={label}>
            <span className="num">{n}</span>
            <span className="muted">{label}</span>
          </Link>
        ))}
      </div>
      <div className="grid">
        <Breakdown
          title="Open cases by priority"
          rows={(['high', 'medium', 'low', 'none'] as const)
            .filter((b) => bands[b])
            .map((b) => [b === 'none' ? 'Not ranked' : BAND_LABELS[b], bands[b] ?? 0])}
        />
        <Breakdown
          title="All cases by status"
          rows={Object.entries(statuses).map(([s, n]) => [STATUS_LABELS[s as Case['status']], n ?? 0])}
        />
        <Breakdown
          title="Open cases by permit status"
          rows={Object.entries(permits).map(([s, n]) => [PERMIT_SHORT[s as Case['permit']['status']], n ?? 0])}
        />
      </div>
      <section className="card">
        <h2>Highest priority open cases</h2>
        {top.length === 0 && <p className="muted">There are no open cases.</p>}
        <ul className="rows">
          {top.map((c) => (
            <li key={c.id}>
              {c.recommendation.status === 'ready_for_review' ? (
                <BandPill band={c.recommendation.priority.band} score={c.recommendation.priority.score} />
              ) : (
                <span className="pill neutral">Not ranked</span>
              )}
              <Link to={`/cases/${c.id}`}>
                {c.change_type ? CHANGE_LABELS[c.change_type] : 'Change'} · {c.id.slice(0, 9)}
              </Link>
              <span>
                {c.recommendation.status === 'ready_for_review'
                  ? ACTION_LABELS[c.recommendation.ranked_actions[0].action]
                  : 'Needs more information'}
              </span>
              <StatusPill status={c.status} />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
