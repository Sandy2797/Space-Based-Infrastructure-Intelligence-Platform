import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, test, vi } from 'vitest';
import Access from '../pages/Access';
import { listInvitations, saveInvitation } from '../api/client';
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer: { id: 'a', role: 'admin' } }) }));
vi.mock('../api/client', () => ({
  USE_MOCK: false,
  ApiError: Error,
  listAreas: async () => [],
  listInvitations: vi.fn(),
  saveInvitation: vi.fn(),
}));
afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetAllMocks();
});
const click = (name: string) => userEvent.click(screen.getByRole('button', { name }));
async function preview(email = 'pilot@example.com') {
  vi.stubEnv('VITE_INVITATIONS', 'false');
  render(<Access />);
  await click('Invitations · Preview');
  await click('+ Invite employee');
  await userEvent.type(screen.getByLabelText('Full name'), 'Pilot');
  await userEvent.type(screen.getByLabelText('Work email'), email);
  await click('Review invitation');
}
test('preview blocks real addresses', async () => {
  await preview('test@example.org');
  expect(screen.getByRole('alert')).toHaveTextContent('fictional');
  expect(saveInvitation).not.toHaveBeenCalled();
});
test('preview retains expired, renewed and revoked states with no writes', async () => {
  await preview();
  await click('Create invitation');
  await click('Advance 24 hours');
  await click('Resend pilot@example.com');
  await click('Resend invitation');
  await click('Revoke pilot@example.com');
  await click('Revoke invitation');
  expect(screen.getByText('revoked', { selector: '.um-pill' })).toBeVisible();
  expect(screen.queryByText('Resend')).toBeNull();
  expect(saveInvitation).not.toHaveBeenCalled();
});
test('preview shares activation with user management', async () => {
  await preview();
  await click('Create invitation');
  await click('User management · Preview');
  await click('Simulate acceptance pilot@example.com');
  await click('Fill sample');
  await click('Activate sample account');
  await click('Back to user management');
  await click('Invitations · Preview');
  expect(screen.getByText('accepted', { selector: '.um-pill' })).toBeVisible();
  expect(saveInvitation).not.toHaveBeenCalled();
});
test('live adapter loads the list and revokes only after confirmation', async () => {
  vi.stubEnv('VITE_INVITATIONS', 'true');
  vi.mocked(listInvitations)
    .mockResolvedValueOnce({
      items: [{ id: 7, full_name: 'Pilot', role: 'reviewer', email: 'pilot@example.com', status: 'pending' }],
      total: 1,
    })
    .mockResolvedValue([]);
  render(<Access />);
  await click('Invitations');
  await screen.findByText('Pilot');
  await click('Revoke pilot@example.com');
  expect(saveInvitation).not.toHaveBeenCalled();
  await click('Revoke invitation');
  expect(saveInvitation).toHaveBeenCalledWith('revoke', expect.objectContaining({ email: 'pilot@example.com' }), '7');
  expect(await screen.findByText(/No invitations yet/)).toBeVisible();
});
test('partial response does not display incomplete counts', async () => {
  vi.stubEnv('VITE_INVITATIONS', 'true');
  vi.mocked(listInvitations).mockResolvedValue({ items: [], total: 4 });
  render(<Access />);
  await click('Invitations');
  expect(await screen.findByRole('alert')).toHaveTextContent('full invitation list');
});
test('direct activation returns to the invitations list with an accepted record', async () => {
  await preview();
  await click('Create invitation');
  await click('Preview activation pilot@example.com');
  await click('Fill sample');
  await click('Activate sample account');
  await click('Back to invitations');
  expect(screen.getByText('accepted', { selector: '.um-pill' })).toBeVisible();
  expect(screen.queryByText('Preview activation')).toBeNull();
  expect(saveInvitation).not.toHaveBeenCalled();
});
