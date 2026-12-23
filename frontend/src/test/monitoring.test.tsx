import { render, screen, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { test, expect, vi } from 'vitest';
import MapPage from '../pages/MapPage';
import { getMapData } from '../api/client';
vi.mock('../components/Maps', () => ({ BAND_COLOR: {}, useMap: () => ({ current: null }) }));
vi.mock('../api/client', async (original) => ({
  ...(await original<typeof import('../api/client')>()),
  getMapData: vi.fn((await original<typeof import('../api/client')>()).getMapData),
}));
function show() {
  render(
    <MemoryRouter>
      <MapPage />
    </MemoryRouter>,
  );
}
test('layer switches and reset control case selection', async () => {
  const user = userEvent.setup();
  show();
  const select = await screen.findByLabelText('Locate case');
  await user.selectOptions(select, 'case-0001');
  expect(screen.getByRole('link', { name: /Open case/ })).toHaveAttribute('href', '/cases/case-0001');
  await user.click(screen.getByRole('checkbox', { name: 'Cases' }));
  expect(select).toBeDisabled();
  expect(screen.queryByRole('link')).toBeNull();
  await user.click(screen.getByText('Reset map'));
  expect(await screen.findByLabelText('Locate case')).toBeEnabled();
});
test('empty and reversed observation dates clear stale case links', async () => {
  show();
  await screen.findByLabelText('Locate case');
  fireEvent.change(screen.getByLabelText('Observed from'), { target: { value: '2099-01-01' } });
  expect(await screen.findByText('No cases match these dates.')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Observed to'), { target: { value: '2026-12-01' } });
  expect(screen.getByRole('alert')).toHaveTextContent('start date is after');
  expect(screen.queryByLabelText('Locate case')).toBeNull();
});
test('a failed map request can be retried', async () => {
  vi.mocked(getMapData).mockRejectedValueOnce(new Error('Offline'));
  show();
  await userEvent.click(await screen.findByText('Try again'));
  expect(await screen.findByLabelText('Locate case')).toBeEnabled();
});
