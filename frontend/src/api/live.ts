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
  if (res.headers.get('content-type')?.startsWith('image/')) return (await res.blob()) as T;
  if (res.status === 204) return undefined as T;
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

// Public endpoint. Never attach the current session or forward server details.
export async function requestPasswordReset(email: string): Promise<void> {
  const offline = 'Cannot reach password recovery. Try again later or contact your administrator.';
  let response: Response;
  try {
    response = await fetch(BASE.replace(/\/+$/, '') + '/auth/password-reset/request', {
      method: 'POST',
      credentials: 'omit',
      redirect: 'error',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.trim() }),
      signal: AbortSignal.timeout(15000),
    });
  } catch {
    throw new Error(offline);
  }
  if (response.status === 429) throw new Error('Too many requests. Please wait before trying again.');
  if (!response.ok || response.headers.get('content-type')?.includes('text/html')) throw new Error(offline);
}

export async function resetPassword(token: string, password: string, confirmation: string) {
  if (password !== confirmation) return 'validation';
  const response = await fetch(BASE.replace(/\/+$/, '') + '/auth/password-reset/confirm', {
    method: 'POST',
    credentials: 'omit',
    redirect: 'error',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, new_password: password }),
    signal: AbortSignal.timeout(15000),
  });
  if ([400, 410].includes(response.status)) return 'invalid';
  if (response.status === 422) return 'validation';
  if (response.status === 429) return 'limited';
  if (response.status === 204 || (response.status === 200 && response.headers.get('content-type')?.includes('application/json'))) {
    logout();
    return 'done';
  }
  throw new Error('Reset unavailable');
}

export async function changePassword(current: string, next: string, confirmation: string) {
  if (!token) throw new ApiError(401, 'Sign in again.');
  if (next !== confirmation) throw new ApiError(422, 'Passwords must match.');
  const session = token;
  const result = await fetch(BASE.replace(/\/+$/, '') + '/auth/password/change', {
    method: 'POST',
    credentials: 'omit',
    redirect: 'error',
    signal: AbortSignal.timeout(15000),
    headers: { Authorization: 'Bearer ' + session, 'Content-Type': 'application/json' },
    body: JSON.stringify({ current_password: current, new_password: next }),
  });
  if (token !== session) throw new ApiError(401, 'Session changed.');
  if (result.status === 204 || (result.status === 200 && result.headers.get('content-type')?.includes('application/json'))) {
    logout();
    return;
  }
  throw new ApiError(result.status, 'Could not confirm password change.');
}

// Invitation responses are refreshed from the list after each mutation.
export const listInvitations = () => request<unknown>('/admin/invitations');
export async function saveInvitation(
  action: 'create' | 'resend' | 'revoke',
  person: { full_name: string; email: string; role: 'analyst' | 'reviewer' },
  id?: string,
) {
  const base = '/admin/invitations';
  if (action === 'create') {
    const { full_name, email, role } = person;
    await request(base, { method: 'POST', body: JSON.stringify({ full_name, email, role }) });
  } else {
    if (!id || !/^[\w-]+$/.test(id)) throw new Error('Invalid invitation ID');
    await request(base + '/' + id + (action === 'resend' ? '/resend' : ''), {
      method: action === 'resend' ? 'POST' : 'DELETE',
    });
  }
}

export async function acceptInvitation(token: string, password: string, confirmation: string) {
  const response = await fetch(BASE.replace(/\/+$/, '') + '/auth/accept-invitation', {
    method: 'POST',
    credentials: 'omit',
    redirect: 'error',
    signal: AbortSignal.timeout(15000),
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, password, password_confirmation: confirmation }),
  });
  if (response.status === 204 || ([200, 201].includes(response.status) && response.headers.get('content-type')?.includes('application/json'))) return 'success';
  if ([400, 409, 410].includes(response.status)) return 'invalid';
  if (response.status === 429) return 'limited';
  if (response.status === 422) return 'validation';
  throw new Error('Activation unavailable');
}

export async function listEmployees(): Promise<unknown> {
  const rows: unknown[] = [];
  for (let offset = 0; offset < 10000; offset += 200) {
    const page = await request<unknown>('/users/directory?limit=200&offset=' + offset);
    if (!Array.isArray(page) || page.length > 200) throw new Error('Invalid directory response');
    rows.push(...page);
    if (page.length < 200) return rows;
  }
  throw new Error('Directory too large to show in full.');
}
export async function setEmployeeStatus(id: string, status: 'active' | 'suspended') {
  if (!/^[\w-]+$/.test(id)) throw new Error('Invalid employee ID');
  await request<unknown>('/users/' + id + '/status', {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}

export function assetReviews() {
  return request<unknown>('/asset-reviews/area-9', { cache: 'no-store' });
}

export function recordAssetReview(body: {
  snapshot: string;
  id: string;
  previous: number;
  status: 'Pending' | 'Held' | 'Excluded';
  evidence: string;
}) {
  return request<unknown>('/asset-reviews/area-9/decisions', { method: 'POST', body: JSON.stringify(body) });
}

export const pilotCatalog = () => request<Record<string,string>>('/pilot-imagery');
export const pilotImage = (file: string) => request<Blob>('/pilot-imagery/' + file);
