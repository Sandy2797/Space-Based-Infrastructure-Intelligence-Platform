import { expect, it } from 'vitest';
import { MOCK_CASES } from '../api/mockData';
import { casesToCsv } from '../lib/csv';

it('writes one row per case and blocks spreadsheet formulas', () => {
  const bad = { ...MOCK_CASES[0], assigned_reviewer: { id: 'x', name: '=1+1' } };
  const lines = casesToCsv([bad]).split('\r\n');
  expect(lines).toHaveLength(2);
  expect(lines[1]).toContain(`"'=1+1"`);
});
