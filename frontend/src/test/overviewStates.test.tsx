import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { expect, test, vi } from 'vitest';
import Overview from '../pages/Overview';
import { listAllCases } from '../api/client';
import { MOCK_CASES } from '../api/mockData';
vi.mock('../viewer', () => ({ useViewer: () => reviewer }));
const reviewer = { viewer: { role: 'reviewer' } };
vi.mock('../api/client', () => ({ listAllCases: vi.fn() }));
test('finished reviewer case links to history without empty open charts', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce([{ ...MOCK_CASES[0], status: 'dismissed' }]);
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  expect(await screen.findByText('No open cases assigned to you')).toBeInTheDocument();
  expect(screen.getByText('View history')).toHaveAttribute('href', '/history');
  expect(screen.queryByText('Open cases by priority')).toBeNull();
  expect(screen.queryByText('Unassigned')).toBeNull();
});
test('no assignments has no status chart', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce([]);
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  expect(await screen.findByText('New assignments will appear here.')).toBeInTheDocument();
  expect(screen.queryByText('All cases by status')).toBeNull();
});
