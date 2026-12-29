import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test, vi } from 'vitest';
import { listAreas } from '../api/client';
import { MOCK_AREAS } from '../api/mockData';
import Access from '../pages/Access';
const setAreaAccess = vi.hoisted(() => vi.fn());
const viewer = vi.hoisted(() => ({ id: 'a', role: 'admin' }));
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer }) }));
vi.mock('../api/client', () => ({ USE_MOCK: false, listAreas: vi.fn(), setAreaAccess }));
beforeEach(() => {
  vi.clearAllMocks();
  viewer.role = 'admin';
  vi.mocked(listAreas).mockResolvedValue(MOCK_AREAS);
});
async function setup() {
  const user = userEvent.setup();
  render(<Access />);
  await user.selectOptions(await screen.findByLabelText('Monitoring area'), '1');
  await user.type(screen.getByLabelText('Analyst user ID'), ' analyst-1 ');
  return user;
}
test.each(['analyst', 'reviewer'])('%s cannot load admin data', (role) => {
  viewer.role = role;
  render(<Access />);
  expect(listAreas).not.toHaveBeenCalled();
  expect(screen.queryByText('Grant access')).toBeNull();
});
test('preview and cancellation never write', async () => {
  const user = await setup();
  expect(screen.getByRole('img')).toBeInTheDocument();
  await user.keyboard('{Enter}');
  await user.click(screen.getByText('Remove access'));
  expect(screen.getByText('Cancel')).toHaveFocus();
  await user.keyboard('{Escape}');
  expect(setAreaAccess).not.toHaveBeenCalled();
  expect(screen.getByText('Remove access')).toBeEnabled();
});
test.each([true, false])('confirms only the selected access change %s', async (active) => {
  const user = await setup();
  vi.mocked(setAreaAccess).mockResolvedValueOnce({
    active,
    changed: active,
    user_id: 'analyst-1',
    monitoring_area_id: 1,
  });
  await user.click(screen.getByText(active ? 'Grant access' : 'Remove access'));
  expect(setAreaAccess).not.toHaveBeenCalled();
  await user.click(screen.getByText(active ? 'Confirm grant' : 'Confirm removal'));
  expect(setAreaAccess).toHaveBeenCalledWith(1, 'analyst-1', active);
  expect(await screen.findByRole('status')).toHaveTextContent(active ? 'Access granted' : 'already had no access');
});
test('unexpected response does not confirm a change', async () => {
  const user = await setup();
  vi.mocked(setAreaAccess).mockResolvedValueOnce({
    active: true,
    changed: true,
    user_id: 'different',
    monitoring_area_id: 1,
  });
  await user.click(screen.getByText('Grant access'));
  await user.click(screen.getByText('Confirm grant'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify');
});
test('failed area list can be retried', async () => {
  vi.mocked(listAreas).mockRejectedValueOnce(new Error('Offline'));
  render(<Access />);
  await userEvent.click(await screen.findByText('Retry'));
  expect(await screen.findByLabelText('Monitoring area')).toBeInTheDocument();
});
