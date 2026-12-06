import type {
  Case, CaseFilters, CaseStatus, Detection, DecisionBody, Page,
} from './types';
import { MOCK_CASES, MOCK_DETECTIONS } from './mockData';

const BASE: string = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';
/** true (default) = built-in sample data; set VITE_USE_MOCK=false to call the real backend */
export const USE_MOCK: boolean = (import.meta.env.VITE_USE_MOCK ?? 'true') === 'true';

export class ApiError extends Error {
  status: number;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // TODO: add the login token once Seif's access control is defined.
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') detail = body.detail;
    } catch {
      /* body was not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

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

// ---------- public API ----------
export async function listCases(f: CaseFilters = {}): Promise<Page<Case>> {
  if (USE_MOCK) {
    await delay();
    const q = f.q?.trim().toLowerCase();
    const items = mockCases
      .filter((c) => !f.status || c.status === f.status)
      .filter((c) => !f.origin_category || c.origin_category === f.origin_category)
      .filter((c) => !f.permit_status || c.permit.status === f.permit_status)
      .filter((c) => !f.band || (c.recommendation.status === 'ready_for_review' && c.recommendation.priority.band === f.band))
      .filter((c) => !q || c.id.toLowerCase().includes(q))
      .sort((a, b) => sortKey(b) - sortKey(a));
    return { items, total: items.length, limit: 50, offset: 0 };
  }
  const params = new URLSearchParams();
  Object.entries(f).forEach(([k, v]) => v && params.set(k, v));
  params.set('sort', 'priority_desc');
  return request<Page<Case>>(`/cases?${params}`);
}

export async function getCase(id: string): Promise<Case> {
  if (USE_MOCK) {
    await delay();
    const c = mockCases.find((x) => x.id === id);
    if (!c) throw new ApiError(404, 'Case not found');
    return structuredClone(c);
  }
  return request<Case>(`/cases/${encodeURIComponent(id)}`);
}

export async function getDetection(id: string): Promise<Detection> {
  if (USE_MOCK) {
    await delay();
    const d = MOCK_DETECTIONS.find((x) => x.id === id);
    if (!d) throw new ApiError(404, 'Detection not found');
    return structuredClone(d);
  }
  return request<Detection>(`/detections/${encodeURIComponent(id)}`);
}

export async function submitDecision(id: string, body: DecisionBody): Promise<Case> {
  if (USE_MOCK) {
    await delay();
    const c = mockCases.find((x) => x.id === id);
    if (!c) throw new ApiError(404, 'Case not found');
    if (!DECIDABLE.includes(c.status)) throw new ApiError(409, `A case that is ${c.status.replace(/_/g, ' ')} cannot be decided yet`);
    if (body.decision === 'choose_action' && !body.chosen_action) throw new ApiError(422, 'Choose an action first');
    c.status = NEXT_STATUS[body.decision];
    c.updated_at = new Date().toISOString();
    return structuredClone(c);
  }
  return request<Case>(`/cases/${encodeURIComponent(id)}/decision`, { method: 'POST', body: JSON.stringify(body) });
}

export const imagePreviewUrl = (imageId: number) => `${BASE}/images/${imageId}/preview`;
