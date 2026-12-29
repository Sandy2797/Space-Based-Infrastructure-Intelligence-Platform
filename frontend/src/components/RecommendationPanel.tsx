import type { Recommendation } from '../api/types';
import { ACTION_LABELS } from '../lib/labels';
import './recommendation.css';

const factors = {
  E: 'Evidence strength',
  U: 'Uncertainty',
  I: 'Infrastructure impact',
  R: 'Permit review need',
  Ur: 'Urgency',
} as const;
const format = (v: number) => v.toFixed(3).replace(/0$/, '');
interface Props {
  recommendation: Recommendation;
  finished: boolean;
  busy: boolean;
  onRecompute?: () => void;
  feedback?: string | null;
}
export default function RecommendationPanel({ recommendation: rec, finished, busy, onRecompute, feedback }: Props) {
  const ready = rec.status === 'ready_for_review';
  const actions = ready ? rec.ranked_actions : [];
  const scores = actions.map((a) => a.score);
  const min = Math.min(0, ...scores);
  const max = Math.max(1, ...scores);
  const position = (value: number) => (100 * (value - min)) / (max - min);
  return (
    <section className="card nbve" aria-labelledby="nbve-title">
      <div className="nbve-head">
        <span>NBVE</span>
        <h2 id="nbve-title">
          {finished ? 'Recorded recommendation' : ready ? 'Recommended next step' : 'More information needed'}
        </h2>
      </div>
      {!ready ? (
        <div className="nbve-notice">
          <strong>No action ranking available</strong>
          {rec.missing.includes('confidence') && (
            <p>Ask an analyst to review the evidence or request more imagery. No score is available.</p>
          )}
          {rec.missing.length > 0 && (
            <>
              <p>Missing inputs</p>
              <ul>
                {rec.missing.map((field) => (
                  <li key={field}>{field === 'current_permit_verification' ? 'Permit result needs to be re-checked' : field.replace(/_/g, ' ')}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      ) : (
        <>
          {rec.unrated_asset_in_range && (
            <p className="nbve-notice">A nearby asset is unrated. Check its importance before deciding to wait.</p>
          )}
          {rec.close_call && actions.length > 1 && (
            <div className="nbve-notice">
              <strong>Close call</strong> · The top two actions scored nearly the same. Compare their reasons before
              deciding.
            </div>
          )}
          {!actions.length ? (
            <p>No actions were returned.</p>
          ) : (
            <>
              <ol aria-label="Ranked actions" className="nbve-list">
                {actions.map(({ action, score, reason, effort_level }, index) => (
                  <li key={action}>
                    <div className="nbve-row">
                      <span className="nbve-rank">{index + 1}</span>
                      <div>
                        <strong>{ACTION_LABELS[action]}</strong>
                        {effort_level && <div className="nbve-hint">Effort · {effort_level}</div>}
                      </div>
                      <b aria-label={'Action score ' + format(score)}>{format(score)}</b>
                    </div>
                    <div className="nbve-track" aria-hidden="true">
                      <span
                        data-negative={score < 0}
                        style={{
                          left: position(Math.min(0, score)) + '%',
                          width: Math.abs(position(score) - position(0)) + '%',
                        }}
                      />
                      {min < 0 && <i style={{ left: position(0) + '%' }} />}
                    </div>
                    <p>{reason}</p>
                  </li>
                ))}
              </ol>
              <p className="nbve-hint">
                Higher scores indicate a better fit after accounting for effort. Scores are separate from detection
                confidence.
              </p>
            </>
          )}
          {rec.flags.length > 0 && (
            <div className="nbve-notice">
              <strong>Evidence limitations</strong>
              <ul>
                {rec.flags.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
            </div>
          )}
          <details className="nbve-factors">
            <summary>Scoring factors</summary>
            <dl>
              {(Object.keys(factors) as Array<keyof typeof factors>).map((key) => (
                <div key={key}>
                  <dt>{factors[key]}</dt>
                  <dd>{format(rec.factors[key])}</dd>
                </div>
              ))}
            </dl>
          </details>
        </>
      )}
      <div className="nbve-footer">
        <span>Engine · {rec.engine_version}</span>
        {onRecompute && !finished && (
          <button className="no-print" disabled={busy} onClick={onRecompute}>
            Recompute
          </button>
        )}
      </div>
      {feedback && <p role="status">{feedback}</p>}
    </section>
  );
}
