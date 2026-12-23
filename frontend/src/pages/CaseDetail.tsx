import { forecastText } from '../lib/forecast';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  assignReviewer,
  getCase,
  getDetection,
  getHistory,
  getImage,
  getPreview,
  listReviewers,
  recomputeCase,
  submitDecision,
} from '../api/client';
import { useViewer } from '../viewer';
import type {
  ActionId,
  Case,
  DecisionType,
  Detection,
  HistoryEvent,
  Reviewer,
  SatelliteImage,
  Side,
} from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { DetailMap } from '../components/Maps';
import { NearbyHistory } from '../components/NearbyHistory';
import {
  ACTION_LABELS,
  CHANGE_LABELS,
  ORIGIN_LABELS,
  PERMIT_LABELS,
  QUALITY_LABELS,
  STATUS_LABELS,
  fmtDate,
  pct,
} from '../lib/labels';

const EVENT_LABELS: Record<HistoryEvent['type'], string> = {
  case_created: 'Case created',
  decision_recorded: 'Decision recorded',
  recommendation_recomputed: 'Recommendation recomputed',
  assignment_changed: 'Reviewer assignment changed',
};

// The backend returns image details and a file reference. The picture is shown once that reference is a web address.
function Preview({ caseId, side, imageId }: { caseId: string; side: Side; imageId: number }) {
  const [image, setImage] = useState<SatelliteImage | null>(null);
  const [src, setSrc] = useState<string | null>(null);
  const { viewer } = useViewer();
  const label = side === 'before' ? 'Before' : 'After';
  useEffect(() => {
    const abort = new AbortController();
    let url = '';
    setImage(null);
    setSrc(null);
    getImage(imageId)
      .then((i) => !abort.signal.aborted && setImage(i))
      .catch(() => {}); // details are optional: reviewers may not be allowed to read them
    getPreview(caseId, side, abort.signal)
      .then((blob) => {
        if (abort.signal.aborted) return;
        url = URL.createObjectURL(blob);
        setSrc(url);
      })
      .catch(() => {});
    return () => {
      abort.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [caseId, side, imageId, viewer]);
  return (
    <figure className="preview">
      {src ? (
        <img src={src} alt={`${label} satellite image`} onError={() => setSrc(null)} />
      ) : (
        <div className="placeholder">Picture not available</div>
      )}
      <figcaption>
        {label}
        {image && `: ${image.provider}, ${fmtDate(image.acquired_at)}, ${image.width} × ${image.height} px`}
      </figcaption>
    </figure>
  );
}

const plain = (s: string) => s.replace(/_/g, ' ');

export default function CaseDetail() {
  const { id = '' } = useParams();
  const [c, setCase] = useState<Case | null>(null);
  const [det, setDet] = useState<Detection | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [chosen, setChosen] = useState<ActionId | ''>('');
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reviewers, setReviewers] = useState<Reviewer[]>([]);
  const [pick, setPick] = useState('');
  const [pending, setPending] = useState<'confirm_change' | 'dismiss' | null>(null);
  const [assignMessage, setAssignMessage] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryEvent[]>([]);
  const { viewer } = useViewer();
  const canSeeHistory = viewer.role !== 'analyst';

  useEffect(() => {
    let cancelled = false;
    setHistory([]);
    if (c && c.id === id && canSeeHistory)
      getHistory(id)
        .then((h) => !cancelled && setHistory(h))
        .catch(() => {});
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- refetch only when the case itself changes
  }, [id, c?.id, c?.updated_at, canSeeHistory]);

  useEffect(() => {
    let cancelled = false;
    setCase(null);
    setDet(null);
    setError(null); // a new case or a new viewer starts clean
    setMessage(null);
    setAssignMessage(null);
    setPending(null);
    setNotes('');
    getCase(id)
      .then(async (cs) => {
        const d = await getDetection(cs.detection_id);
        if (cancelled) return;
        setCase(cs);
        setDet(d);
        if (cs.recommendation.status === 'ready_for_review') setChosen(cs.recommendation.ranked_actions[0].action);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [id, viewer]);

  const canAssign = viewer.role === 'admin';
  useEffect(() => {
    if (canAssign)
      listReviewers()
        .then(setReviewers)
        .catch(() => setReviewers([]));
  }, [canAssign]);
  useEffect(() => {
    setPick(c?.assigned_reviewer_id ?? '');
  }, [c?.assigned_reviewer_id]);

  if (error)
    return (
      <p className="error" role="alert">
        Could not load this case: {error}. <Link to="/cases">Back to the case queue</Link>
      </p>
    );
  if (!c || !det) return <p role="status">Loading case…</p>;

  const rec = c.recommendation;
  const roleAllowsDecision = viewer.role !== 'analyst';
  const decidable = roleAllowsDecision && ['ready_for_review', 'in_review', 'awaiting_verification'].includes(c.status);

  // 409: the case changed. 404: it is gone. Either way, what is on screen is out of date.
  async function refreshIfStale(e: unknown) {
    const { status } = e as { status?: number };
    if (status !== 409 && status !== 404) return false;
    try {
      const fresh = await getCase(id);
      setCase(fresh);
      if (fresh.recommendation.status === 'ready_for_review') setChosen(fresh.recommendation.ranked_actions[0].action);
    } catch (again) {
      setError((again as Error).message);
    }
    return true;
  }

  async function decide(decision: DecisionType) {
    setPending(null);
    setBusy(true);
    setMessage(null);
    try {
      const updated = await submitDecision(id, {
        decision,
        chosen_action: decision === 'choose_action' ? chosen || undefined : undefined,
        notes: notes.trim() || undefined,
      });
      setCase(updated);
      setMessage('Decision saved.');
    } catch (e) {
      const err = e as Error & { status?: number };
      const stale = await refreshIfStale(e);
      setMessage(
        err.status === 403
          ? 'You do not have permission to do this.'
          : `Could not save the decision: ${err.message}${stale ? '. The case was reloaded; check it and try again.' : ''}`,
      );
    } finally {
      setBusy(false);
    }
  }

  const canRecompute = viewer.role !== 'reviewer' && !['confirmed_change', 'dismissed', 'closed'].includes(c.status);

  async function recompute() {
    setBusy(true);
    setMessage(null);
    try {
      const updated = await recomputeCase(id);
      setCase(updated);
      if (updated.recommendation.status === 'ready_for_review')
        setChosen(updated.recommendation.ranked_actions[0].action);
      setMessage('Recommendation recomputed.');
    } catch (e) {
      await refreshIfStale(e);
      setMessage(`Could not recompute: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  async function saveAssignment() {
    setBusy(true);
    setAssignMessage(null);
    try {
      const updated = await assignReviewer(id, pick || null);
      setCase(updated);
      setAssignMessage(
        updated.assigned_reviewer
          ? `Assigned to ${updated.assigned_reviewer.name}.`
          : 'Reviewer removed. The case is now unassigned.',
      );
    } catch (e) {
      const err = e as Error & { status?: number };
      await refreshIfStale(e);
      setAssignMessage(
        err.status === 403 ? 'You do not have permission to do this.' : `Could not save the assignment: ${err.message}`,
      );
    } finally {
      setBusy(false);
    }
  }

  const lastDecision = history
    .filter((h) => h.type === 'decision_recorded')
    .sort((a, b) => a.occurred_at.localeCompare(b.occurred_at))
    .slice(-1)[0]?.details as { chosen_action?: ActionId; notes?: string } | undefined;

  return (
    <>
      <p className="muted small">
        <Link to="/cases">Cases</Link> / {c.id}
      </p>
      <div className="head">
        <h1>
          {c.change_type ? CHANGE_LABELS[c.change_type] : 'Change'} · {ORIGIN_LABELS[c.origin_category].toLowerCase()}
        </h1>
        <div className="pills">
          {rec.status === 'ready_for_review' && <BandPill band={rec.priority.band} score={rec.priority.score} />}
          <span className="pill neutral">
            {c.assigned_reviewer ? `Assigned to ${c.assigned_reviewer.name}` : 'Unassigned'}
          </span>
          <StatusPill status={c.status} />
        </div>
      </div>

      <div className="buttons no-print">
        <button onClick={() => window.print()}>Print or save report</button>
      </div>

      <div className="split detail">
        <div className="col">
          <section className="card">
            <h2>Before and after evidence</h2>
            <div className="previews">
              <Preview caseId={c.id} side="before" imageId={c.before_image_id} />
              <Preview caseId={c.id} side="after" imageId={c.after_image_id} />
            </div>
            <p className="muted small">
              Change observed {fmtDate(det.observed_at)}. The original images stay untouched in storage.
            </p>
          </section>
          <section className="card">
            <h2>Location and nearby assets</h2>
            <DetailMap point={c.point} detection={det} asset={c.nearest_asset} />
          </section>
          <NearbyHistory id={c.id} point={c.point} />
        </div>

        <div className="col">
          <section className="card accent">
            <h2>Recommended next step</h2>
            {rec.status === 'ready_for_review' ? (
              <>
                <p className="big">{ACTION_LABELS[rec.ranked_actions[0].action]}</p>
                <p className="muted small">Score {rec.ranked_actions[0].score.toFixed(2)}</p>
                <p>{rec.ranked_actions[0].reason}</p>
                {rec.close_call && <p className="note">Close call: the next option scores almost the same.</p>}
                {rec.ranked_actions.length > 1 && (
                  <>
                    <h3>Other options</h3>
                    <ul className="plain">
                      {rec.ranked_actions.slice(1).map((a) => (
                        <li key={a.action}>
                          <strong>{ACTION_LABELS[a.action]}</strong> ({a.score.toFixed(2)}): {a.reason}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
                {rec.flags.length > 0 && <p className="muted small">Notes: {rec.flags.join('; ')}.</p>}
              </>
            ) : (
              <p>No ranking yet. Missing: {rec.missing.join(', ')}. The case will be ranked once this arrives.</p>
            )}
            {canRecompute && (
              <div className="buttons">
                <button disabled={busy} onClick={recompute}>
                  Recompute
                </button>
              </div>
            )}
          </section>

          <section className="card">
            <h2>Evidence summary</h2>
            <dl>
              <dt>Confidence</dt>
              <dd>{pct(c.confidence)}</dd>
              <dt>Image quality</dt>
              <dd>{QUALITY_LABELS[det.quality_level]}</dd>
              <dt>Quality warnings</dt>
              <dd>{det.quality_flags?.length ? det.quality_flags.map(plain).join(', ') : 'None reported'}</dd>
              <dt>Evidence quality</dt>
              <dd>
                {Object.entries(det.evidence_quality ?? {})
                  .map(([k, v]) => `${plain(k)}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
                  .join('; ') || 'Not reported'}
              </dd>
              <dt>Origin</dt>
              <dd>{ORIGIN_LABELS[c.origin_category]}</dd>
              <dt>Permit status</dt>
              <dd>{PERMIT_LABELS[c.permit.status]}</dd>
              {c.permit.status === 'not_applicable' && c.origin_category === 'uncertain' && (
                <>
                  <dt>Permit note</dt>
                  <dd>The origin is uncertain, so this is not an exemption from needing a permit.</dd>
                </>
              )}
              <dt>Permit record</dt>
              <dd>{c.permit.record_ref ?? 'Reference not shown'}</dd>
              <dt>Last search attempted</dt>
              <dd>{c.permit.checked_at ? fmtDate(c.permit.checked_at) : 'Not recorded'}</dd>
              <dt>Nearest asset</dt>
              <dd>
                {c.nearest_asset
                  ? `${c.nearest_asset.name}, ${c.nearest_asset.distance_m} m (criticality ${c.nearest_asset.criticality ?? 'unknown'})`
                  : 'None in range'}
              </dd>
              <dt>Forecast risk</dt>
              <dd>{det.forecast ? forecastText(det.forecast) : 'No forecast'}</dd>
              <dt>Model version</dt>
              <dd>{det.model_version}</dd>
            </dl>
          </section>

          {canAssign && (
            <section className="card no-print">
              <h2>Assign reviewer</h2>
              <label>
                Reviewer
                <select value={pick} onChange={(e) => setPick(e.target.value)} disabled={busy}>
                  <option value="">Unassigned</option>
                  {reviewers.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name ?? r.id}
                    </option>
                  ))}
                </select>
              </label>
              <div className="buttons">
                <button disabled={busy || pick === (c.assigned_reviewer_id ?? '')} onClick={saveAssignment}>
                  Save assignment
                </button>
              </div>
              {assignMessage && <p role="status">{assignMessage}</p>}
              <p className="muted small">
                Reviewers only see the cases assigned to them. An unassigned case is invisible to every reviewer.
              </p>
            </section>
          )}

          <section className="card print-only">
            <h2>Review record</h2>
            <dl>
              <dt>Status</dt>
              <dd>{STATUS_LABELS[c.status]}</dd>
              <dt>Reviewer</dt>
              <dd>{c.assigned_reviewer?.name ?? 'Unassigned'}</dd>
              {canSeeHistory && (
                <>
                  <dt>Chosen step</dt>
                  <dd>{lastDecision?.chosen_action ? ACTION_LABELS[lastDecision.chosen_action] : 'None recorded'}</dd>
                  <dt>Notes</dt>
                  <dd>{lastDecision?.notes || 'None recorded'}</dd>
                </>
              )}
            </dl>
            <p className="small">
              Report created {fmtDate(new Date().toISOString())}. The platform only recommends and makes no legal
              finding.
            </p>
          </section>

          <section className="card no-print">
            <h2>Review decision</h2>
            {rec.status === 'ready_for_review' && (
              <label>
                Next step to take
                <select
                  value={chosen}
                  onChange={(e) => setChosen(e.target.value as ActionId)}
                  disabled={!decidable || busy}
                >
                  {rec.ranked_actions.map((a) => (
                    <option key={a.action} value={a.action}>
                      {ACTION_LABELS[a.action]}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              Notes
              <textarea
                value={notes}
                maxLength={2000}
                onChange={(e) => setNotes(e.target.value)}
                disabled={!decidable || busy}
              />
              <span className="muted small">{notes.length} / 2000 characters</span>
            </label>
            <div className="buttons">
              <button
                className="primary"
                disabled={!decidable || busy || !chosen}
                onClick={() => decide('choose_action')}
              >
                Choose this step
              </button>
              <button disabled={!decidable || busy} onClick={() => setPending('confirm_change')}>
                Confirm change
              </button>
              <button disabled={!decidable || busy} onClick={() => setPending('dismiss')}>
                Dismiss
              </button>
            </div>
            {pending && decidable && (
              <div className="note" role="alertdialog" aria-label="Please confirm">
                <p>
                  {pending === 'dismiss' ? 'Dismiss this case?' : 'Confirm this change?'} The case will be finished and
                  cannot be decided again.
                </p>
                <div className="buttons">
                  <button disabled={busy} onClick={() => decide(pending)}>
                    {pending === 'dismiss' ? 'Yes, dismiss' : 'Yes, confirm'}
                  </button>
                  <button onClick={() => setPending(null)}>Cancel</button>
                </div>
              </div>
            )}
            {!decidable && (
              <p className="muted small">
                {roleAllowsDecision
                  ? 'This case cannot be decided in its current status.'
                  : 'Your role cannot record decisions.'}
              </p>
            )}
            {message && <p role="status">{message}</p>}
            <p className="muted small">
              The platform only recommends. It makes no legal finding and sends no one to site.
            </p>
          </section>

          {canSeeHistory && history.length > 0 && (
            <section className="card">
              <h2>History</h2>
              <ul className="plain">
                {history.map((h, i) => (
                  <li key={i}>
                    {fmtDate(h.occurred_at)}: {EVENT_LABELS[h.type]} ({STATUS_LABELS[h.to_status].toLowerCase()})
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </>
  );
}
