import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import * as mock from '../api/mock';
import { evidenceStrength } from '../lib/labels';
import CaseQueue from '../pages/CaseQueue';
import CaseDetail from '../pages/CaseDetail';

vi.mock('../components/Maps', () => ({ DetailMap: () => null, OverviewMap: () => null }));
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer: mock.MOCK_VIEWERS[2] }) }));

beforeEach(() => mock.setMockViewer(mock.MOCK_VIEWERS[2]));

function show(path = '/cases') {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/cases" element={<CaseQueue />} />
        <Route path="/cases/:id" element={<CaseDetail />} />
      </Routes>
    </MemoryRouter>,
  );
}

test('reviewer can clear a filter with no matches and see assigned cases again', async () => {
  show();
  await screen.findByRole('link', { name: /case-0001/ });
  expect(screen.getByRole('columnheader', { name: 'Calculated evidence strength' })).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText('Case status'), 'dismissed');
  expect(await screen.findByText('No cases match these filters.')).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText('Case status'), '');
  expect(await screen.findByRole('link', { name: /case-0001/ })).toBeInTheDocument();
});

test('unfiltered reviewer with no assignments sees the assignment message', async () => {
  mock.setMockViewer({ role: 'reviewer', id: 'empty', label: 'No assignments' });
  show();
  expect(await screen.findByText('No cases are assigned to you right now.')).toBeInTheDocument();
});

test('open-only view counts as a filter when all assigned cases are finished', async () => {
  await Promise.all(['case-0001', 'case-0002'].map((id) => mock.submitDecision(id, { decision: 'dismiss' })));
  show('/cases?open=1');
  expect(await screen.findByText('No cases match these filters.')).toBeInTheDocument();
});

test('detail separates computed strength from reported quality and displays the selected asset', async () => {
  show('/cases/case-0001');
  expect((await screen.findByText('Calculated evidence strength')).nextElementSibling).toHaveTextContent('Strong');
  expect(screen.getByText('Reported image quality')).toBeInTheDocument();
  expect(screen.getByText('Reported evidence quality')).toBeInTheDocument();
  expect(screen.getByText('Highest-impact asset').nextElementSibling).toHaveTextContent('Pipeline station, 80 m');
  expect(await screen.findByText(/this case/)).toBeInTheDocument();
});

test('strength bands keep the original cutoffs and the live example', async () => {
  const c = structuredClone(await mock.getCase('case-0001'));
  if (c.recommendation.status !== 'ready_for_review') throw new Error('Expected ranked case');
  for (const [score, label] of [
    [0.399, 'Weak'],
    [0.4, 'Fair'],
    [0.435, 'Fair'],
    [0.7, 'Strong'],
  ] as const) {
    c.recommendation.factors.E = score;
    expect(evidenceStrength(c)).toBe(label);
  }
});
