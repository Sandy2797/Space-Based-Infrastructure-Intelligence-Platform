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

test('coverage keeps zero values and distinguishes omitted forecasts from explicit null', async () => {
  const base = MOCK_CASES[0];
  const forecast = { risk: 0, uncertainty: 0, window_days: 30, model_version: 'synthetic' };
  vi.mocked(listAllCases).mockResolvedValueOnce([
    { ...base, id: 'zero', confidence: 0, forecast },
    { ...base, id: 'absent', confidence: null, forecast: null },
    { ...base, id: 'legacy', confidence: null, forecast: undefined },
    { ...base, id: 'finished', status: 'dismissed', forecast },
  ]);
  render(<MemoryRouter><Overview /></MemoryRouter>);
  const region = await screen.findByRole('region', { name: 'Evidence for open cases' });
  expect(region).toHaveTextContent('Confidence reported1 of 3');
  expect(region).toHaveTextContent('Forecast supplied1 of 2 known');
  expect(region).toHaveTextContent('Forecast model identified1 of 1');
  expect(region).toHaveTextContent('unknown for 1 of these cases');
});

test('a legacy case response cannot establish that forecasts are absent', async () => {
  vi.mocked(listAllCases).mockResolvedValueOnce([{ ...MOCK_CASES[0], forecast: undefined }]);
  render(<MemoryRouter><Overview /></MemoryRouter>);
  const region = await screen.findByRole('region', { name: 'Evidence for open cases' });
  expect(region).toHaveTextContent('Forecast suppliedUnknown');
  expect(region).toHaveTextContent('Forecast model identifiedUnknown');
});
