import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, test, expect, vi } from 'vitest';
import Access from '../pages/Access';
import { Directory } from '../pages/Directory';
import { listEmployees, setEmployeeStatus } from '../api/client';
const viewer = vi.hoisted(() => ({ id: 'self', role: 'admin' }));
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer }) }));
vi.mock('../api/client', () => ({
  USE_MOCK: false,
  listAreas: async () => [],
  listEmployees: vi.fn(),
  setEmployeeStatus: vi.fn(),
}));
const click = (name: string) => userEvent.click(screen.getByRole('button', { name }));
const person = {
  id: 'review',
  email: 'test@example.com',
  role: 'reviewer' as const,
  full_name: 'Test User',
  status: 'active',
};
afterEach(() => {
  viewer.role = 'admin';
  vi.resetAllMocks();
  vi.unstubAllEnvs();
});
async function open(live = false) {
  vi.stubEnv('VITE_EMPLOYEE_DIRECTORY', String(live));
  render(<Access />);
  await click(live ? 'Employee directory' : 'Employee directory · Preview');
}
test.each(['analyst', 'reviewer'])('no directory for %s', (role) => {
  viewer.role = role;
  vi.stubEnv('VITE_EMPLOYEE_DIRECTORY', 'true');
  render(<Access />);
  expect(screen.queryByText('Employee directory')).toBeNull();
  expect(listEmployees).not.toHaveBeenCalled();
});
test('self, last admin and inactive accounts are protected', () => {
  render(
    <Directory
      users={[
        { ...person, role: 'admin' },
        { ...person, id: 'self' },
        { ...person, id: 'disabled', status: 'inactive' },
      ]}
      currentId="self"
      onChange={vi.fn()}
    />,
  );
  for (const reason of ['Your account', 'Last active administrator', 'Inactive account'])
    expect(screen.getByText(reason)).toBeVisible();
  expect(screen.queryByRole('button', { name: /Suspend |Reactivate / })).toBeNull();
});
test('preview allows cancellation, suspension and reactivation without server calls', async () => {
  await open();
  await click('Suspend analyst@example.com');
  await click('Cancel');
  await click('Suspend analyst@example.com');
  await click('Suspend');
  expect(screen.getByRole('status')).toHaveTextContent('now suspended');
  await click('Reactivate analyst@example.com');
  await click('Reactivate');
  expect(screen.getByRole('status')).toHaveTextContent('now active');
  expect(listEmployees).not.toHaveBeenCalled();
  expect(setEmployeeStatus).not.toHaveBeenCalled();
});
test('combines name and role filters and restores the directory', async () => {
  await open();
  await userEvent.selectOptions(screen.getByLabelText('Employee role'), 'analyst');
  await userEvent.type(screen.getByLabelText('Search employees'), 'reviewer');
  expect(screen.getByText(/No employees match/)).toBeVisible();
  await click('Clear filters');
  expect(screen.getByText('Demo Reviewer')).toBeVisible();
});
test('live change requires confirmation and a fresh list', async () => {
  vi.mocked(listEmployees)
    .mockResolvedValueOnce([person])
    .mockResolvedValueOnce({ items: [{ ...person, status: 'suspended' }], total: 1 });
  await open(true);
  await click('Suspend test@example.com');
  expect(setEmployeeStatus).not.toHaveBeenCalled();
  await click('Suspend');
  expect(setEmployeeStatus).toHaveBeenCalledWith('review', 'suspended');
  expect(await screen.findByRole('status')).toHaveTextContent('now suspended');
});
test('partial results never expose actions', async () => {
  vi.mocked(listEmployees).mockResolvedValue({ items: [person], total: 10 });
  await open(true);
  expect(await screen.findByRole('alert')).toBeVisible();
  expect(screen.queryByText('Suspend')).toBeNull();
});
test('stale response does not falsely confirm suspension', async () => {
  vi.mocked(listEmployees).mockResolvedValue([person]);
  await open(true);
  await click('Suspend test@example.com');
  await click('Suspend');
  expect(await screen.findByRole('alert')).toBeVisible();
  expect(screen.queryByRole('status')).toBeNull();
});
