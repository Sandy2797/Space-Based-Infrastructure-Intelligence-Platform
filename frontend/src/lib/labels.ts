import type {
  ActionId,
  Case,
  Band,
  CaseStatus,
  ChangeType,
  OriginCategory,
  PermitStatus,
  QualityLevel,
} from '../api/types';

export const ACTION_LABELS: Record<ActionId, string> = {
  A1: 'Request additional imagery',
  A2: 'Request permit information',
  A3: 'Analyst desk review',
  A4: 'Recommend field inspection',
  A5: 'Monitor at next revisit',
};

export const STATUS_LABELS: Record<CaseStatus, string> = {
  new: 'New',
  needs_more_information: 'Needs more information',
  ready_for_review: 'Ready for review',
  in_review: 'In review',
  awaiting_verification: 'Awaiting verification',
  confirmed_change: 'Change confirmed',
  dismissed: 'Dismissed',
  closed: 'Closed',
};

export const ORIGIN_LABELS: Record<OriginCategory, string> = {
  human_made: 'Human-made',
  natural: 'Natural',
  uncertain: 'Uncertain',
};

// Never use "violation" or "illegal": the platform makes no legal finding.
export const PERMIT_LABELS: Record<PermitStatus, string> = {
  matched: 'Matches permit records',
  mismatch: 'Does not match permit records – review required',
  no_record: 'No record found – unverified',
  insufficient_data: 'Not enough data to check',
  not_applicable: 'Not applicable',
};

export const PERMIT_SHORT: Record<PermitStatus, string> = {
  matched: 'Matches records',
  mismatch: 'Does not match records',
  no_record: 'No record found',
  insufficient_data: 'Not enough data',
  not_applicable: 'Not applicable',
};

export const QUALITY_LABELS: Record<QualityLevel, string> = {
  good: 'Good',
  fair: 'Fair',
  poor: 'Weak',
  unknown: 'Unknown',
};

export const CHANGE_LABELS: Record<ChangeType, string> = {
  construction: 'Construction',
  demolition: 'Demolition',
  land_disturbance: 'Land disturbance',
  other: 'Other change',
};

export const BAND_LABELS: Record<Band, string> = { high: 'High', medium: 'Medium', low: 'Low' };

export const pct = (v: number | null) => (v == null ? 'Unavailable' : `${Math.round(v * 100)}%`);
export const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });

export function evidenceStrength(c: Case): string {
  const rec = c.recommendation;
  if (rec.status !== 'ready_for_review' || rec.factors.E == null) return 'Unknown';
  const score = rec.factors.E;
  return score >= 0.7 ? 'Strong' : score >= 0.4 ? 'Fair' : 'Weak';
}
