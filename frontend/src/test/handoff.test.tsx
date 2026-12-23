import { getPreview } from '../api/live';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import * as mock from '../api/mock';
import CaseDetail from '../pages/CaseDetail';
import CaseQueue from '../pages/CaseQueue';

vi.mock('../components/Maps', () => ({ DetailMap: () => null, OverviewMap: () => null }));
beforeEach(() => mock.resetMock());

const at = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/cases" element={<CaseQueue />} />
        <Route path="/cases/:id" element={<CaseDetail />} />
      </Routes>
    </MemoryRouter>,
  );

test('dismissing asks first', async () => {
  at('/cases/case-0001');
  await userEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
  expect((await mock.getCase('case-0001')).status).toBe('ready_for_review');
  await userEvent.click(screen.getByRole('button', { name: 'Yes, dismiss' }));
  expect(await screen.findByText('Decision saved.')).toBeInTheDocument();
  expect((await mock.getCase('case-0001')).status).toBe('dismissed');
});

test('the high priority link filters the queue', async () => {
  at('/cases?open=1&band=high');
  expect(await screen.findByRole('link', { name: /case-0001/ })).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /case-0002/ })).not.toBeInTheDocument();
});

test('a preview is accepted only when it is a PNG', async () => {
  const reply = (type: string) => vi.fn().mockResolvedValue(new Response('x', { headers: { 'content-type': type } }));
  vi.stubGlobal('fetch', reply('image/png'));
  await expect(getPreview('c1', 'before')).resolves.toBeTruthy();
  vi.stubGlobal('fetch', reply('text/html'));
  await expect(getPreview('c1', 'after')).rejects.toThrow('No preview');
  vi.unstubAllGlobals();
});
