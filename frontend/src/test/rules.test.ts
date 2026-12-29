import { expect, test } from 'vitest';
import * as mock from '../api/mock';
import * as labels from '../lib/labels';

const viewAs = (label: string) => mock.setMockViewer(mock.MOCK_VIEWERS.find((v) => v.label === label)!);

test('a reviewer sees only assigned cases', async () => {
  viewAs('Reviewer B');
  const { items } = await mock.listCases();
  expect(items.map((c) => c.id)).toEqual(['case-0004']);
  await expect(mock.getCase('case-0001')).rejects.toMatchObject({ status: 404 });
});

test('an analyst cannot record a decision', async () => {
  viewAs('Analyst');
  await expect(mock.submitDecision('case-0001', { decision: 'dismiss' })).rejects.toMatchObject({ status: 403 });
});

test('a finished case cannot be decided again', async () => {
  await mock.submitDecision('case-0001', { decision: 'confirm_change' });
  await expect(mock.submitDecision('case-0001', { decision: 'dismiss' })).rejects.toMatchObject({ status: 409 });
});

test('the date range narrows the map', async () => {
  expect((await mock.getMapData({ from: '2027-01-01' })).detectionIds).toHaveLength(0);
  expect((await mock.getMapData({ to: '2026-11-20' })).detectionIds).toHaveLength(5);
});

test('the wording never states a legal finding', () => {
  const text = JSON.stringify(Object.values(labels).filter((v) => typeof v === 'object'));
  expect(text).not.toMatch(/illegal|violation/i);
});
