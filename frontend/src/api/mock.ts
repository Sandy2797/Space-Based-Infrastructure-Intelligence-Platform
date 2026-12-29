import { forecastsById } from '../lib/forecast';
// The in-memory sample backend. Nothing here calls the network.
import { ApiError } from './errors';
import type {
  Case,
  CaseFilters,
  CaseStatus,
  Detection,
  DecisionBody,
  HistoryEvent,
  MapData,
  Page,
  Reviewer,
  Viewer,
  DateRange,
  SatelliteImage,
} from './types';
import { MOCK_AREAS, MOCK_ASSETS, MOCK_CASES, MOCK_DETECTIONS, MOCK_REVIEWERS } from './mockData';

// ---------- simulated viewer (sample-data mode only) ----------
export const MOCK_VIEWERS: Viewer[] = [
  { id: 'adm-1', role: 'admin', label: 'Admin' },
  { id: 'ana-1', role: 'analyst', label: 'Analyst' },
  { id: 'rev-1', role: 'reviewer', label: 'Reviewer A' },
  { id: 'rev-2', role: 'reviewer', label: 'Reviewer B' },
];
let viewer: Viewer = MOCK_VIEWERS[0];
export function setMockViewer(v: Viewer): void {
  viewer = v;
}

/** A reviewer only sees cases assigned to them; everything else behaves as if it did not exist (404). */
const inScope = (c: Case) => viewer.role !== 'reviewer' || c.assigned_reviewer_id === viewer.id;

// ---------- mock backend (in memory, resets on reload) ----------
let mockCases: Case[] = structuredClone(MOCK_CASES);
const delay = () => new Promise((r) => setTimeout(r, 150));

const sortKey = (c: Case) => (c.recommendation.status === 'ready_for_review' ? c.recommendation.priority.score : -1);

const NEXT_STATUS = {
  choose_action: 'awaiting_verification',
  confirm_change: 'confirmed_change',
  dismiss: 'dismissed',
} as const;

const DECIDABLE: CaseStatus[] = ['ready_for_review', 'in_review', 'awaiting_verification'];

function applyFilters(cases: Case[], f: CaseFilters): Case[] {
  const q = f.q?.trim().toLowerCase();
  let assigned: (c: Case) => boolean = () => true;
  if (f.assigned_to === 'unassigned') assigned = (c) => c.assigned_reviewer_id === null;
  else if (f.assigned_to === 'me') {
    if (viewer.role !== 'reviewer') throw new ApiError(422, 'assigned_to=me needs a reviewer account');
    assigned = (c) => c.assigned_reviewer_id === viewer.id;
  } else if (f.assigned_to) assigned = (c) => c.assigned_reviewer_id === f.assigned_to;
  return cases
    .filter(assigned)
    .filter((c) => !f.status || c.status === f.status)
    .filter((c) => !f.origin_category || c.origin_category === f.origin_category)
    .filter((c) => !f.permit_status || c.permit.status === f.permit_status)
    .filter(
      (c) => !f.band || (c.recommendation.status === 'ready_for_review' && c.recommendation.priority.band === f.band),
    )
    .filter((c) => !q || c.id.toLowerCase().includes(q))
    .sort((a, b) => sortKey(b) - sortKey(a));
}

const mockEvents: Record<string, HistoryEvent[]> = {};
function record(c: Case, type: HistoryEvent['type'], from: CaseStatus, details: Record<string, unknown>) {
  c.updated_at = new Date().toISOString();
  (mockEvents[c.id] ??= []).push({
    type,
    occurred_at: c.updated_at,
    actor_id: viewer.id,
    from_status: from,
    to_status: c.status,
    details,
  });
}
function mockCase(id: string): Case {
  const c = mockCases.find((x) => x.id === id);
  if (!c || !inScope(c)) throw new ApiError(404, 'Case not found');
  return c;
}
const forbidden = () => new ApiError(403, 'Insufficient permissions.');

export async function listCases(f: CaseFilters = {}): Promise<Page<Case>> {
  await delay();
  const items = applyFilters(mockCases.filter(inScope), f).map(c => ({
    ...c, forecast: MOCK_DETECTIONS.find(d => d.id === c.detection_id)?.forecast,
  }));
  return { items, total: items.length, limit: 200, offset: 0 };
}

export async function getCase(id: string): Promise<Case> {
  await delay();
  return structuredClone(mockCase(id));
}

export async function getDetection(id: string): Promise<Detection> {
  await delay();
  const d = MOCK_DETECTIONS.find((x) => x.id === id);
  if (!d) throw new ApiError(404, 'Detection not found');
  return structuredClone(d);
}

export async function submitDecision(id: string, body: DecisionBody): Promise<Case> {
  await delay();
  const c = mockCase(id);
  if (viewer.role === 'analyst') throw forbidden();
  if (!DECIDABLE.includes(c.status)) throw new ApiError(409, `A case with status '${c.status}' cannot be decided`);
  const from = c.status;
  c.status = NEXT_STATUS[body.decision];
  record(c, 'decision_recorded', from, { ...body });
  return structuredClone(c);
}

export async function recomputeCase(id: string): Promise<Case> {
  await delay();
  const c = mockCase(id);
  if (viewer.role === 'reviewer') throw forbidden();
  record(c, 'recommendation_recomputed', c.status, {});
  return structuredClone(c);
}

export async function getHistory(id: string): Promise<HistoryEvent[]> {
  await delay();
  const c = mockCase(id);
  if (viewer.role === 'analyst') throw forbidden();
  const created: HistoryEvent = {
    type: 'case_created',
    occurred_at: c.created_at,
    actor_id: null,
    from_status: null,
    to_status: mockEvents[id]?.[0]?.from_status ?? c.status,
    details: {},
  };
  return structuredClone([created, ...(mockEvents[id] ?? [])]);
}

export async function listReviewers(): Promise<Reviewer[]> {
  await delay();
  if (viewer.role !== 'admin') throw forbidden();
  return structuredClone(MOCK_REVIEWERS);
}

export async function assignReviewer(caseId: string, reviewerId: string | null): Promise<Case> {
  await delay();
  if (viewer.role !== 'admin') throw forbidden();
  const c = mockCase(caseId);
  const reviewer = reviewerId === null ? null : (MOCK_REVIEWERS.find((r) => r.id === reviewerId) ?? null);
  if (reviewerId !== null && !reviewer) throw new ApiError(422, 'Reviewer not found');
  const previous = c.assigned_reviewer_id;
  c.assigned_reviewer_id = reviewerId;
  c.assigned_reviewer = reviewer;
  c.assignment_status = reviewerId ? 'assigned' : 'unassigned';
  record(c, 'assignment_changed', c.status, { previous_reviewer_id: previous, new_reviewer_id: reviewerId });
  return structuredClone(c);
}

export async function getMapData({ from, to }: DateRange): Promise<MapData> {
  await delay();
  const shown = MOCK_DETECTIONS.filter((d) => {
    const day = d.observed_at.slice(0, 10);
    return (!from || day >= from) && (!to || day <= to);
  });
  const detectionIds = shown.map((d) => d.id);
  return structuredClone({ areas: MOCK_AREAS, assets: MOCK_ASSETS, detectionIds, forecasts: forecastsById(shown) });
}

/** Test helper: put the sample cases back as they started. */
export function resetMock(): void {
  mockCases = structuredClone(MOCK_CASES);
  Object.keys(mockEvents).forEach((k) => delete mockEvents[k]);
  viewer = MOCK_VIEWERS[0];
}

export async function getImage(id: number): Promise<SatelliteImage> {
  await delay();
  const acquired_at = id % 2 ? '2026-10-20T08:30:00Z' : '2026-11-20T08:30:00Z';
  return {
    id,
    provider: 'Sample provider',
    file_reference: `samples/${id}.tif`,
    acquired_at,
    width: 1024,
    height: 1024,
  };
}
export async function listAreas(): Promise<MapData['areas']> {
  await delay();
  return structuredClone(MOCK_AREAS);
}
export async function setAreaAccess(areaId: number, userId: string, active: boolean): Promise<void> {
  await delay();
  if (viewer.role !== 'admin') throw forbidden();
  if (!MOCK_AREAS.some((a) => a.id === areaId)) throw new ApiError(404, 'Monitoring area not found');
  if (active && userId !== 'ana-1') throw new ApiError(404, 'User not found');
}

// Sample mode has no pictures.
export async function getPreview(): Promise<Blob> {
  throw new Error('No preview');
}
