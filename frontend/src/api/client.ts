// The only file the screens import for data. It picks sample data or the real backend.
import * as live from './live';
import * as mock from './mock';
import type { Case, CaseFilters } from './types';

/** true (default) = built-in sample data; set VITE_USE_MOCK=false to call the real backend */
export const USE_MOCK: boolean = (import.meta.env.VITE_USE_MOCK ?? 'true') !== 'false';

export { ApiError } from './errors';
export { login, logout, fetchMe, hasToken, setSessionExpiredHandler } from './live';
export { MOCK_VIEWERS, setMockViewer } from './mock';

const api = USE_MOCK ? mock : live;
export const {
  listCases,
  getCase,
  getDetection,
  submitDecision,
  recomputeCase,
  getHistory,
  listReviewers,
  assignReviewer,
  getMapData,
  getImage,
  getPreview,
  listAreas,
  setAreaAccess,
} = api;

/** Every case the signed-in user may see, following the pages of the list. */
export async function listAllCases(filters: CaseFilters = {}): Promise<Case[]> {
  const all: Case[] = [];
  for (;;) {
    const page = await api.listCases(filters, all.length);
    all.push(...page.items);
    if (all.length >= page.total || page.items.length === 0) return all;
  }
}
export { requestPasswordReset } from './live';
export { resetPassword } from './live';
export { changePassword } from './live';
export { listInvitations, saveInvitation } from './live';
export { acceptInvitation } from './live';
export { listEmployees, setEmployeeStatus } from './live';

export { pilotCatalog, pilotImage } from './live';
