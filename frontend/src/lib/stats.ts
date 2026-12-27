import type { Case, CaseStatus } from '../api/types';

export const FINISHED: CaseStatus[] = ['confirmed_change', 'dismissed', 'closed'];
export const isOpen = (c: Case) => !FINISHED.includes(c.status);

export function countBy<K extends string>(cases: Case[], key: (c: Case) => K): Partial<Record<K, number>> {
  const out: Partial<Record<K, number>> = {};
  cases.forEach((c) => (out[key(c)] = (out[key(c)] ?? 0) + 1));
  return out;
}

export const bandOf = (c: Case) =>
  c.recommendation.status === 'ready_for_review' ? c.recommendation.priority.band : 'none';
export const scoreOf = (c: Case) =>
  c.recommendation.status === 'ready_for_review' ? c.recommendation.priority.score : -1;
