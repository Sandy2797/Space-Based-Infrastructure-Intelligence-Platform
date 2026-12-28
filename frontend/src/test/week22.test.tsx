import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ViewerProvider } from '../viewer';
import Navigation from '../Navigation';
import { beforeEach, expect, test, vi } from 'vitest';
import * as mock from '../api/mock';
import CaseDetail from '../pages/CaseDetail';
import CaseQueue from '../pages/CaseQueue';

vi.mock('../components/Maps', () => ({ DetailMap: () => null, OverviewMap: () => null }));
beforeEach(() => mock.resetMock());

const at = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ViewerProvider><Navigation /><Routes>
        <Route path="/cases" element={<CaseQueue />} />
        <Route path="/cases/:id" element={<CaseDetail />} />
      </Routes></ViewerProvider>
    </MemoryRouter>,
  );


test('Week 22 A stays unranked after recomputation', async () => {
  at('/cases/case-0005');
  expect(await screen.findByText('Confidence')).toBeInTheDocument();
  await userEvent.click(await screen.findByRole('button', { name: 'Recompute' }));
  await screen.findByText('Recommendation recomputed.');
  const a = await mock.getCase('case-0005');
  expect(a.confidence).toBeNull();
  expect(a.status).toBe('needs_more_information');
  await expect(mock.submitDecision(a.id, { decision: 'dismiss' })).rejects.toMatchObject({ status: 409 });
});

test('Week 22 B changes reviewer and records one decision', async () => {
  const id = 'case-0001';
  at('/cases/' + id);
  await screen.findByText('Save assignment');
  const picker = await screen.findByLabelText('Reviewer');
  await within(picker).findByRole('option', { name: 'Reviewer B' });
  await userEvent.selectOptions(picker, 'rev-2');
  await userEvent.click(screen.getByRole('button', { name: 'Save assignment' }));
  await screen.findByText('Assigned to Reviewer B.');
  await userEvent.selectOptions(screen.getByLabelText('Viewing as'), 'Reviewer A');
  await expect(mock.getCase(id)).rejects.toMatchObject({ status: 404 });
  await userEvent.selectOptions(screen.getByLabelText('Viewing as'), 'Reviewer B');
  await userEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
  await userEvent.click(screen.getByRole('button', { name: 'Yes, dismiss' }));
  expect((await mock.getCase(id)).status).toBe('dismissed');
  const events = (await mock.getHistory(id)).filter(e => e.type === 'decision_recorded');
  expect(events).toHaveLength(1);
  expect(events[0].actor_id).toBe('rev-2');
});
