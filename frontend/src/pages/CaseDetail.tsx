import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { USE_MOCK, getCase, getDetection, imagePreviewUrl, submitDecision } from '../api/client';
import type { ActionId, Case, DecisionType, Detection } from '../api/types';
import { BandPill, StatusPill } from '../components/Pills';
import { DetailMap } from '../components/Maps';
import {
  ACTION_LABELS, CHANGE_LABELS, ORIGIN_LABELS, PERMIT_LABELS, QUALITY_LABELS, fmtDate, pct,
} from '../lib/labels';

function Preview({ imageId, caption }: { imageId: number; caption: string }) {
  const [failed, setFailed] = useState(false);
  return (
    <figure className="preview">
      {USE_MOCK || failed ? (
        <div className="placeholder">Image preview not available yet</div>
      ) : (
        <img src={imagePreviewUrl(imageId)} alt={caption} onError={() => setFailed(true)} />
      )}
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

export default function CaseDetail() {
  const { id = '' } = useParams();
  const [c, setCase] = useState<Case | null>(null);
  const [det, setDet] = useState<Detection | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [chosen, setChosen] = useState<ActionId | ''>('');
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setCase(null);
    setDet(null);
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
  }, [id]);

  if (error) return <p className="error" role="alert">Could not load this case: {error}. <Link to="/">Back to the case queue</Link></p>;
  if (!c || !det) return <p role="status">Loading case…</p>;

  const rec = c.recommendation;
  const decidable = ['ready_for_review', 'in_review', 'awaiting_verification'].includes(c.status);

  async function decide(decision: DecisionType) {
    setBusy(true);
    setMessage(null);
    try {
      const updated = await submitDecision(id, {
        decision,
        chosen_action: decision === 'choose_action' ? (chosen || undefined) : undefined,
        notes: notes.trim() || undefined,
      });
      setCase(updated);
      setMessage('Decision saved.');
    } catch (e) {
      setMessage(`Could not save the decision: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <p className="muted small"><Link to="/">Cases</Link> / {c.id}</p>
      <div className="head">
        <h1>{c.change_type ? CHANGE_LABELS[c.change_type] : 'Change'} · {ORIGIN_LABELS[c.origin_category].toLowerCase()}</h1>
        <div className="pills">
          {rec.status === 'ready_for_review' && <BandPill band={rec.priority.band} score={rec.priority.score} />}
          <StatusPill status={c.status} />
        </div>
      </div>

      <div className="split detail">
        <div className="col">
          <section className="card">
            <h2>Before and after evidence</h2>
            <div className="previews">
              <Preview imageId={c.before_image_id} caption="Before" />
              <Preview imageId={c.after_image_id} caption={`After, observed ${fmtDate(det.observed_at)}`} />
            </div>
            <p className="muted small">Previews only. The original images stay untouched in storage.</p>
          </section>
          <section className="card">
            <h2>Location and nearby assets</h2>
            <DetailMap detection={det} asset={c.nearest_asset} />
          </section>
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
                        <li key={a.action}><strong>{ACTION_LABELS[a.action]}</strong> ({a.score.toFixed(2)}): {a.reason}</li>
                      ))}
                    </ul>
                  </>
                )}
                {rec.flags.length > 0 && <p className="muted small">Notes: {rec.flags.join('; ')}.</p>}
              </>
            ) : (
              <p>No ranking yet. Missing: {rec.missing.join(', ')}. The case will be ranked once this arrives.</p>
            )}
          </section>

          <section className="card">
            <h2>Evidence summary</h2>
            <dl>
              <dt>Confidence</dt><dd>{pct(c.confidence)}</dd>
              <dt>Image quality</dt><dd>{QUALITY_LABELS[det.evidence.quality_level]}</dd>
              <dt>Origin</dt><dd>{ORIGIN_LABELS[c.origin_category]}</dd>
              <dt>Permit status</dt><dd>{PERMIT_LABELS[c.permit.status]}</dd>
              <dt>Nearest asset</dt>
              <dd>{c.nearest_asset ? `${c.nearest_asset.name}, ${c.nearest_asset.distance_m} m (criticality ${c.nearest_asset.criticality}/5)` : 'None in range'}</dd>
              <dt>Forecast risk</dt>
              <dd>{det.forecast ? `${det.forecast.risk.toFixed(1)} over ${det.forecast.window_days} days, with uncertainty` : 'No forecast'}</dd>
              <dt>Model version</dt><dd>{det.model_version}</dd>
            </dl>
          </section>

          <section className="card">
            <h2>Analyst decision</h2>
            {rec.status === 'ready_for_review' && (
              <label>Next step to take
                <select value={chosen} onChange={(e) => setChosen(e.target.value as ActionId)} disabled={!decidable || busy}>
                  {rec.ranked_actions.map((a) => <option key={a.action} value={a.action}>{ACTION_LABELS[a.action]}</option>)}
                </select>
              </label>
            )}
            <label>Notes
              <textarea value={notes} onChange={(e) => setNotes(e.target.value)} disabled={!decidable || busy} />
            </label>
            <div className="buttons">
              <button className="primary" disabled={!decidable || busy || !chosen} onClick={() => decide('choose_action')}>Choose this step</button>
              <button disabled={!decidable || busy} onClick={() => decide('confirm_change')}>Confirm change</button>
              <button disabled={!decidable || busy} onClick={() => decide('dismiss')}>Dismiss</button>
            </div>
            {!decidable && <p className="muted small">This case cannot be decided in its current status.</p>}
            {message && <p role="status">{message}</p>}
            <p className="muted small">The platform only recommends. It makes no legal finding and sends no one to site.</p>
          </section>
        </div>
      </div>
    </>
  );
}
