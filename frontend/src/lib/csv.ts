import type { Case } from '../api/types';
import { CHANGE_LABELS, ORIGIN_LABELS, PERMIT_SHORT, STATUS_LABELS } from './labels';
import { bandOf } from './stats';

// A leading = + - @ would run as a formula when the file is opened in Excel.
const cell = (v: string) => `"${(/^[=+\-@\t\r]/.test(v) ? `'${v}` : v).replace(/"/g, '""')}"`;

export function casesToCsv(cases: Case[]): string {
  const head = ['Case', 'Change', 'Origin', 'Priority', 'Status', 'Permit status', 'Reviewer', 'Last updated'];
  const rows = cases.map((c) => [
    c.id,
    c.change_type ? CHANGE_LABELS[c.change_type] : 'Unknown',
    ORIGIN_LABELS[c.origin_category],
    bandOf(c) === 'none' ? 'Not ranked' : bandOf(c),
    STATUS_LABELS[c.status],
    PERMIT_SHORT[c.permit.status],
    c.assigned_reviewer?.name ?? '',
    c.updated_at,
  ]);
  return [head, ...rows].map((r) => r.map(cell).join(',')).join('\r\n');
}

export function downloadCsv(name: string, cases: Case[]) {
  const url = URL.createObjectURL(new Blob(['\ufeff', casesToCsv(cases)], { type: 'text/csv' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
