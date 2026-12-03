import type { Band, CaseStatus } from '../api/types';
import { BAND_LABELS, STATUS_LABELS } from '../lib/labels';

export function BandPill({ band, score }: { band: Band; score: number }) {
  return (
    <span className={`pill band-${band}`}>
      {BAND_LABELS[band]} {score.toFixed(2)}
    </span>
  );
}

export function StatusPill({ status }: { status: CaseStatus }) {
  return <span className="pill neutral">{STATUS_LABELS[status]}</span>;
}
