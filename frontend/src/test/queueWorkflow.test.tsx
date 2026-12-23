import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { test, expect, vi } from 'vitest';
import { MOCK_CASES } from '../api/mockData';
import { listAllCases } from '../api/client';
import { downloadCsv } from '../lib/csv';
import CaseQueue from '../pages/CaseQueue';
vi.mock('../components/Maps', () => ({ OverviewMap: () => <div>Queue map</div> }));
vi.mock('../api/client', async (original) => ({
  ...(await original<typeof import('../api/client')>()),
  listAllCases: vi.fn(),
}));
vi.mock('../lib/csv', () => ({ downloadCsv: vi.fn() }));
test('queue paginates the sorted list and exports every matching case', async () => {
  const user = userEvent.setup();
  const rows = Array.from({ length: 11 }, (_, i) => ({
    ...MOCK_CASES[0],
    id: 'item-' + i,
    updated_at: new Date(2026, 1, i + 1).toISOString(),
  }));
  vi.mocked(listAllCases).mockResolvedValue(rows);
  render(
    <MemoryRouter initialEntries={['/cases?offset=200']}>
      <CaseQueue />
    </MemoryRouter>,
  );
  await screen.findByText('11 cases');
  expect(listAllCases).toHaveBeenCalledWith({});
  await user.click(screen.getByText('Next'));
  expect(screen.getByRole('link', { name: /item-10/ })).toBeInTheDocument();
  await user.selectOptions(screen.getByLabelText('Sort by'), 'updated');
  expect(screen.getAllByRole('link')[0]).toHaveTextContent('item-10');
  await user.click(screen.getByText('Show map'));
  expect(screen.getByText('Queue map')).toBeInTheDocument();
  await user.click(screen.getByText('Export report (CSV)'));
  expect(downloadCsv).toHaveBeenCalledWith('case-queue.csv', [...rows].reverse());
});
test('a failed refresh clears stale results and retry restores the queue', async () => {
  const user = userEvent.setup();
  vi.mocked(listAllCases)
    .mockResolvedValueOnce(MOCK_CASES)
    .mockRejectedValueOnce(new Error('Offline'))
    .mockResolvedValueOnce([]);
  render(
    <MemoryRouter>
      <CaseQueue />
    </MemoryRouter>,
  );
  await screen.findByText('5 cases');
  await user.selectOptions(screen.getByLabelText('Priority'), 'high');
  await screen.findByRole('alert');
  expect(screen.getByText('Export report (CSV)')).toBeDisabled();
  expect(screen.queryByRole('link')).toBeNull();
  await user.click(screen.getByText('Try again'));
  expect(await screen.findByText('No cases match these filters.')).toBeInTheDocument();
});
