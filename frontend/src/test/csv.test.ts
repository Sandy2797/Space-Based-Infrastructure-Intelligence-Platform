import { expect, it } from 'vitest';
import { MOCK_CASES } from '../api/mockData';
import { casesToCsv } from '../lib/csv';

it('writes one row per case and blocks spreadsheet formulas', () => {
  const bad = { ...MOCK_CASES[0], assigned_reviewer: { id: 'x', name: '=1+1' } };
  const lines = casesToCsv([bad]).split('\r\n');
  expect(lines).toHaveLength(2);
  expect(lines[1]).toContain(`"'=1+1"`);
});

it('exports the permit status without restricted evidence', () => {
  const sample = MOCK_CASES[0];
  const restricted = { ...sample, permit: { ...sample.permit,
    record_ref: 'private-record', geometry: 'private-geometry', source_id: 'private-source' } };
  const csv = casesToCsv([restricted]);
  expect(csv).toContain('Permit status');
  expect(csv).toEqual(casesToCsv([sample]));
  expect(csv).not.toContain('private-');
});
