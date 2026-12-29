import { render, screen, fireEvent, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { test, expect, vi } from 'vitest';
import History from '../pages/History';
import { listAllCases } from '../api/client';
import { downloadCsv } from '../lib/csv';
import { MOCK_CASES } from '../api/mockData';
vi.mock('../api/client', async (original) => ({
  ...(await original<typeof import('../api/client')>()),
  listAllCases: vi.fn(),
}));
vi.mock('../lib/csv', () => ({ downloadCsv: vi.fn() }));
const rows = Array.from({ length: 11 }, (_, i) => ({
  ...MOCK_CASES[0],
  id: 'sample-id-' + i,
  status: 'dismissed' as const,
  updated_at: new Date(2026, 11, i + 1, 23, 59).toISOString(),
}));
function show() {
  render(
    <MemoryRouter>
      <History />
    </MemoryRouter>,
  );
}
test('all filtered rows are exported and printed even on the final page', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce([...rows, MOCK_CASES[0], { ...MOCK_CASES[1], status: 'closed' }]);
  const user = userEvent.setup();
  show();
  await screen.findByText('12 cases');
  await user.selectOptions(screen.getByLabelText('Outcome'), 'dismissed');
  await user.selectOptions(screen.getByLabelText('Sort by'), 'oldest');
  await user.click(screen.getByText('Next'));
  expect(screen.getAllByRole('link')).toHaveLength(1);
  await user.click(screen.getByText('Export report (CSV)'));
  expect(downloadCsv).toHaveBeenCalledWith('sample-history.csv', rows);
  fireEvent(window, new Event('beforeprint'));
  expect(screen.getAllByRole('link')).toHaveLength(11);
  expect(screen.getAllByRole('link')[10]).toHaveTextContent('sample-id-10');
  fireEvent(window, new Event('afterprint'));
  expect(screen.getAllByRole('link')).toHaveLength(1);
});
test('local date filters include the entire last day and reject reversed dates', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce(rows);
  show();
  await screen.findByText('11 cases');
  const change = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  change('Updated from', '2026-12-02');
  change('Updated to', '2026-12-02');
  expect(within(screen.getByRole('table')).getByRole('link')).toHaveAttribute('href', '/cases/sample-id-1');
  change('Updated to', '2026-12-01');
  expect(screen.getByRole('alert')).toBeVisible();
  expect(screen.getByText('Print or save PDF')).toBeDisabled();
  expect(screen.getByText('Export report (CSV)')).toBeDisabled();
});
test('search accepts full case IDs and clear filters restores results', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce(rows);
  show();
  await screen.findByText('11 cases');
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('Case ID'), 'SAMPLE-ID-10');
  expect(screen.getByRole('link')).toHaveAttribute('href', '/cases/sample-id-10');
  await user.type(screen.getByLabelText('Case ID'), 'X');
  expect(screen.getByText('No finished cases match these filters.')).toBeVisible();
  await user.click(screen.getByText('Clear filters'));
  expect(screen.getByText('11 cases')).toBeVisible();
});
test('retry after a failed request distinguishes empty history', async () => {
  vi.mocked(listAllCases).mockRejectedValueOnce(new Error('Offline')).mockResolvedValueOnce([]);
  show();
  await userEvent.click(await screen.findByText('Try again'));
  expect(await screen.findByText('No finished cases yet.')).toBeVisible();
});
