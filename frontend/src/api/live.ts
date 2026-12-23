// Calls to the real backend. Nothing here uses sample data.
import { ApiError } from './errors';
import { forecastsById } from '../lib/forecast';
import type {
  Case,
  Side,
  CaseFilters,
  Detection,
  DecisionBody,
  HistoryEvent,
  MapData,
  Reviewer,
  User,
  Page,
  DateRange,
  SatelliteImage,
} from './types';

const BASE: string = import.meta.env.VITE_API_BASE_URL || '/api/v1';

// ---------- login token (live mode) ----------
const KEY = 'nbve.token';
let token: string | null = null;
try {
  token = sessionStorage.getItem(KEY);
} catch {
  /* storage blocked: the token then lives in memory only */
}
function setToken(value: string | null) {
  token = value;
  try {
    if (value) sessionStorage.setItem(KEY, value);
    else sessionStorage.removeItem(KEY);
  } catch {
    /* storage blocked */
  }
}

let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler;
}
export const hasToken = () => token !== null;
export const logout = () => setToken(null);

const UNREACHABLE = import.meta.env.DEV
  ? 'Cannot reach the backend. Check that it is running on port 8000'
  : 'Cannot connect to the service. Check your connection and try again.';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {};
  if (init?.body) headers['Content-Type'] = 'application/json';
  const sent = token;
  if (sent) headers.Authorization = `Bearer ${sent}`;
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, UNREACHABLE);
  }
  if (!res.ok) {
    let detail = '';
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') detail = body.detail;
      else if (Array.isArray(body?.detail)) detail = body.detail.map((d: { msg?: string }) => d.msg).join('; ');
    } catch {
      /* body was not JSON */
    }
    if (res.status === 401 && sent) {
      setToken(null);
      onSessionExpired();
    }
    const fallback =
      res.status >= 500
        ? import.meta.env.DEV
          ? `${UNREACHABLE}, then look at its terminal`
          : 'The service could not complete the request. Please try again.'
        : res.statusText;
    throw new ApiError(res.status, detail || fallback);
  }
  return res.json() as Promise<T>;
}

export async function login(email: string, password: string): Promise<User> {
  const res = await request<{ access_token: string; user: User }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
  setToken(res.access_token);
  return res.user;
}
export const fetchMe = () => request<User>('/auth/me');

const casePath = (id: string) => `/cases/${encodeURIComponent(id)}`;

export async function listCases(f: CaseFilters = {}, offset = 0): Promise<Page<Case>> {
  const params = new URLSearchParams({ limit: '200', offset: String(offset) });
  Object.entries(f).forEach(([k, v]) => v && params.set(k, v));
  return request<Page<Case>>(`/cases?${params}`);
}
export const getCase = (id: string) => request<Case>(casePath(id));
export const getDetection = (id: string) => request<Detection>(`/detections/${encodeURIComponent(id)}`);
export const submitDecision = (id: string, body: DecisionBody) =>
  request<Case>(`${casePath(id)}/decision`, { method: 'POST', body: JSON.stringify(body) });
export const recomputeCase = (id: string) => request<Case>(`${casePath(id)}/recompute`, { method: 'POST' });
export const getHistory = async (id: string) =>
  (await request<{ events: HistoryEvent[] }>(`${casePath(id)}/history`)).events;
export async function listReviewers(): Promise<Reviewer[]> {
  const users = await request<{ id: string; full_name: string | null }[]>('/users?role=reviewer');
  return users.map((u) => ({ id: u.id, name: u.full_name }));
}
export const assignReviewer = (id: string, reviewerId: string | null) =>
  request<Case>(`${casePath(id)}/assignment`, { method: 'PATCH', body: JSON.stringify({ reviewer_id: reviewerId }) });

/** Boundaries, assets and the ids of detections observed in the date range. */
export async function getMapData(range: DateRange): Promise<MapData> {
  const params = new URLSearchParams();
  if (range.from) params.set('start_date', range.from);
  if (range.to) params.set('end_date', range.to);
  const [areas, assets, detections] = await Promise.all([
    request<MapData['areas']>('/monitoring-areas'),
    request<MapData['assets']>('/infrastructure-assets'),
    request<Detection[]>(`/detections?${params}`),
  ]);
  return { areas, assets, detectionIds: detections.map((d) => d.id), forecasts: forecastsById(detections) };
}

export const getImage = (id: number) => request<SatelliteImage>(`/images/${id}`);
/** Sandy's proposed case preview route. The token goes in a header, never in the address. */
export async function getPreview(caseId: string, side: Side, signal?: AbortSignal): Promise<Blob> {
  const res = await fetch(`${BASE}${casePath(caseId)}/images/${side}/preview`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: 'no-store',
    signal,
  });
  if (res.status === 401 && token) {
    setToken(null);
    onSessionExpired();
  }
  if (!res.ok || !res.headers.get('content-type')?.startsWith('image/png'))
    throw new ApiError(res.status, 'No preview');
  return res.blob();
}
export const listAreas = () => request<MapData['areas']>('/monitoring-areas');
export const setAreaAccess = (areaId: number, userId: string, active: boolean) =>
  request<unknown>(`/monitoring-areas/${areaId}/access/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ active }),
  });
