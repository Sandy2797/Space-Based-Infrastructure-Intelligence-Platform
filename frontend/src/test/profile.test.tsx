import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, test, vi } from 'vitest';
import Profile from '../pages/Profile';
import * as api from '../api/client';
const signOut = vi.fn();
vi.mock('../viewer', () => ({
  useViewer: () => ({ viewer: { label: 'Sample', email: 'sample@example.com', role: 'analyst' }, signOut }),
}));
vi.mock('../api/client', () => ({ USE_MOCK: false, changePassword: vi.fn(), ApiError: Error }));
afterEach(() => {
  vi.unstubAllEnvs();
  vi.clearAllMocks();
});
async function start(live = false, confirm = 'fictional new password') {
  vi.stubEnv('VITE_CHANGE_PASSWORD', String(live));
  const user = userEvent.setup();
  render(<Profile />);
  await user.type(screen.getByLabelText('Current password'), 'fictional original');
  await user.type(screen.getByLabelText('New password'), 'fictional new password');
  await user.type(screen.getByLabelText('Confirm new password'), confirm);
  await user.click(screen.getByText(live ? 'Update password' : 'Try preview'));
}
test('profile shows identity and local preview never calls server', async () => {
  await start();
  expect(screen.getByText('sample@example.com')).toBeVisible();
  expect(screen.getByRole('status')).toHaveTextContent('unchanged');
  expect(api.changePassword).not.toHaveBeenCalled();
  expect(signOut).not.toHaveBeenCalled();
});
test('rejects mismatches', async () => {
  await start(true, 'different');
  expect(screen.getByRole('alert')).toHaveTextContent('do not match');
  expect(api.changePassword).not.toHaveBeenCalled();
});
test('confirmed change signs out', async () => {
  await start(true);
  expect(api.changePassword).toHaveBeenCalledWith(
    'fictional original',
    'fictional new password',
    'fictional new password',
  );
  expect(signOut).toHaveBeenCalledOnce();
});
test('failed change keeps the user on the form', async () => {
  vi.mocked(api.changePassword).mockRejectedValueOnce(new Error('internal'));
  await start(true);
  expect(screen.getByRole('alert')).toHaveTextContent('Could not confirm');
  expect(signOut).not.toHaveBeenCalled();
});
test('each eye toggles only its own field and reset hides all', async () => {
  const user = userEvent.setup();
  render(<Profile />);
  await user.click(screen.getByRole('button', { name: 'Show new password' }));
  expect(screen.getByLabelText('New password')).toHaveAttribute('type', 'text');
  expect(screen.getByLabelText('Current password')).toHaveAttribute('type', 'password');
  expect(screen.getByLabelText('Confirm new password')).toHaveAttribute('type', 'password');
  await user.click(screen.getByText('Clear fields'));
  expect(screen.getByLabelText('New password')).toHaveAttribute('type', 'password');
});
test('the checklist updates when any field changes and clears on reset', async () => {
  const user = userEvent.setup();
  render(<Profile />);
  const rules = screen.getAllByRole('listitem');
  for (const label of ['Current password', 'New password', 'Confirm new password'])
    await user.type(screen.getByLabelText(label), 'fictional password');
  expect(rules.map((item) => item.dataset.met)).toEqual(['true', 'false', 'true']);
  await user.type(screen.getByLabelText('Current password'), '2');
  expect(rules[1]).toHaveAttribute('data-met', 'true');
  await user.click(screen.getByText('Clear fields'));
  expect(rules.every((item) => item.dataset.met === 'false')).toBe(true);
});
test('analyst sees role-specific guidance and a read-only email', () => {
  render(<Profile />);
  expect(screen.getByText(/monitoring areas/)).toBeVisible();
  expect(screen.getByText('Analyst')).toBeVisible();
  expect(screen.queryByDisplayValue('sample@example.com')).toBeNull();
});
