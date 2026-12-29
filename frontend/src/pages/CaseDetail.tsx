import ConfirmAction from '../components/ConfirmAction';
import RecommendationPanel from '../components/RecommendationPanel';
import './caseDetail.css';
import SatelliteEvidence from '../components/SatelliteEvidence';
import { forecastText } from '../lib/forecast';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  assignReviewer,
  getCase,
  getDetection,
  getHistory,
  listReviewers,
  recomputeCase,
  submitDecision,
} from '../api/client';
import { useViewer } from '../viewer';
import type { ActionId, Case, DecisionType, Detection, HistoryEvent, Reviewer } from '../api/types';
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
  evidenceStrength,
  fmtDate,
  pct,
} from '../lib/labels';

const EVENT_LABELS: Record<HistoryEvent['type'], string> = {
  case_created: 'Case created',
  decision_recorded: 'Decision recorded',
  recommendation_recomputed: 'Recommendation recomputed',
  assignment_changed: 'Reviewer assignment changed',
};

const plain = (s: string) => s.replace(/_/g, ' ');

export default function CaseDetail() {
  const { id } = useParams();
  const { viewer } = useViewer();
  return <CaseContent key={JSON.stringify([id, viewer.id, viewer.role])} />;
}

function CaseContent() {
  const { id = '' } = useParams();
  const [c, setCase] = useState<Case | null>(null);
  const [det, setDet] = useState<Detection | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [chosen, setChosen] = useState<ActionId | ''>('');
  const [rankingMessage, setRankingMessage] = useState<string | null>(null);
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
        setChosen(
          cs.recommendation.status === 'ready_for_review' ? (cs.recommendation.ranked_actions[0]?.action ?? '') : '',
        );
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
  if (!c || !det)
    return (
      <p className="sb-loading" role="status">
        Loading case…
      </p>
    );

  const rec = c.recommendation;
  const validChoice = rec.status === 'ready_for_review' && rec.ranked_actions.some((a) => a.action === chosen);
  const roleAllowsDecision =
    viewer.role === 'admin' || (viewer.role === 'reviewer' && viewer.id === c.assigned_reviewer_id);
  const finished = ['confirmed_change', 'dismissed', 'closed'].includes(c.status);
  const decidable = roleAllowsDecision && ['ready_for_review', 'in_review', 'awaiting_verification'].includes(c.status);

  // 409: the case changed. 404: it is gone. Either way, what is on screen is out of date.
  async function refreshIfStale(e: unknown) {
    const { status } = e as { status?: number };
    if (status !== 409 && status !== 404) return false;
    try {
      const fresh = await getCase(id);
      setCase(fresh);
      setChosen(
        fresh.recommendation.status === 'ready_for_review'
          ? (fresh.recommendation.ranked_actions[0]?.action ?? '')
          : '',
      );
    } catch (again) {
      setError((again as Error).message);
    }
    return true;
  }

  async function decide(decision: DecisionType) {
    if (decision === 'choose_action' && !validChoice) return;
    setPending(null);
    setRankingMessage(null);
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
    setPending(null);
    setRankingMessage('Recomputing…');
    try {
      const updated = await recomputeCase(id);
      setCase(updated);
      setChosen(
        updated.recommendation.status === 'ready_for_review'
          ? (updated.recommendation.ranked_actions[0]?.action ?? '')
          : '',
      );
      setRankingMessage('Recommendation recomputed.');
    } catch (e) {
      await refreshIfStale(e);
      setRankingMessage(`Could not recompute: ${(e as Error).message}`);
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
    <article className="cd">
      <div className="cd-top">
        <div>
          <Link to="/cases" className="no-print">
            ← Case queue
          </Link>
          <span>Case {c.id}</span>
        </div>
        <button className="no-print" onClick={() => window.print()}>
          Print or save report
        </button>
      </div>
      <div className="cd-title">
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

      <div className="split detail">
        <div className="col">
          <section className="card">
            <h2>Before and after evidence</h2>
            <div className="sat-pair">
              <SatelliteEvidence caseId={c.id} side="before" imageId={c.before_image_id} />
              <SatelliteEvidence caseId={c.id} side="after" imageId={c.after_image_id} />
            </div>
            <p className="muted small">Observed {fmtDate(det.observed_at)}</p>
          </section>
          <section className="card">
            <h2>Location and nearby assets</h2>
            <DetailMap point={c.point} detection={det} asset={c.nearest_asset} />
          </section>
          <section className="card">
            <h2>Evidence summary</h2>
            <dl className="evidence-summary">
              <dt>Confidence</dt>
              <dd>{pct(c.confidence)}</dd>
              <dt>Calculated evidence strength</dt>
              <dd>{evidenceStrength(c)}</dd>
              <dt>Reported image quality</dt>
              <dd>{QUALITY_LABELS[det.quality_level]}</dd>
              <dt>Quality warnings</dt>
              <dd>{det.quality_flags?.length ? det.quality_flags.map(plain).join(', ') : 'None reported'}</dd>
              <dt>Component ID</dt>
              <dd>{det.component_id ?? 'Not reported'}</dd>
              <dt>Component pixels</dt>
              <dd>{det.pixel_count?.toLocaleString('en-US') ?? 'Not reported'}</dd>
              <dt>Reported area</dt>
              <dd>{det.area_m2 == null ? 'Not reported' : det.area_m2.toLocaleString('en-US') + ' m²'}</dd>
              <dt>Change score</dt>
              <dd>{det.change_score == null ? 'Not reported' : String(det.change_score) + ' (raw score)'}</dd>
              <dt>Threshold metadata</dt>
              <dd>{det.threshold && Object.keys(det.threshold).length ? 'Supplied' : 'Not reported'}</dd>
              <dt>Reported evidence quality</dt>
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
              <dt>Last search attempted</dt>
              <dd>{c.permit.checked_at ? fmtDate(c.permit.checked_at) : 'Not recorded'}</dd>
              <dt>Highest-impact asset</dt>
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

          <NearbyHistory id={c.id} point={c.point} />
        </div>

        <div className="col">
          <RecommendationPanel
            recommendation={rec}
            finished={finished}
            busy={busy}
            onRecompute={canRecompute ? recompute : undefined}
            feedback={rankingMessage}
          />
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
            {decidable ? (
              <>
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
                    disabled={!decidable || busy || !validChoice}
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
                  <ConfirmAction
                    title={pending === 'dismiss' ? 'Dismiss this case?' : 'Confirm this change?'}
                    confirmLabel={pending === 'dismiss' ? 'Yes, dismiss' : 'Yes, confirm'}
                    onCancel={() => setPending(null)}
                    onConfirm={() => decide(pending)}
                    danger={pending === 'dismiss'}
                    busy={busy}
                  >
                    <p>Case {c.id}</p>
                    <p>This decision will finish the case. You cannot record another decision afterward.</p>
                  </ConfirmAction>
                )}
              </>
            ) : (
              <div className="cd-outcome">
                <strong>{STATUS_LABELS[c.status]}</strong>
                <p>
                  {finished
                    ? 'Review complete. No further decision is required.'
                    : !roleAllowsDecision
                      ? 'You have read-only access. Decisions are reserved for the assigned reviewer or an administrator.'
                      : 'This case cannot be decided in its current status.'}
                </p>
                {canSeeHistory && lastDecision?.chosen_action && <p>{ACTION_LABELS[lastDecision.chosen_action]}</p>}
                {canSeeHistory && lastDecision?.notes && <p>{lastDecision.notes}</p>}
              </div>
            )}
            {message && <p role="status">{message}</p>}
            <p className="muted small">
              The platform only recommends. It makes no legal finding and sends no one to site.
            </p>
          </section>

          {canSeeHistory && history.length > 0 && (
            <section className="card">
              <h2>History</h2>
              <ul className="cd-events">
                {history.map((h, i) => (
                  <li key={i}>
                    <strong>{EVENT_LABELS[h.type]}</strong> · {STATUS_LABELS[h.to_status]}
                    <time dateTime={h.occurred_at}>{fmtDate(h.occurred_at)}</time>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </article>
  );
}
