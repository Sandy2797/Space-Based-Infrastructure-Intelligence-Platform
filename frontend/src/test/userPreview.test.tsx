import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { test, expect, vi } from 'vitest';
import Access from '../pages/Access';
const viewer = vi.hoisted(() => ({ id: '1', role: 'admin' }));
const write = vi.hoisted(() => vi.fn());
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer }) }));
vi.mock('../api/client', () => ({ listAreas: async () => [], setAreaAccess: write, USE_MOCK: false }));
const click = (name: string) => userEvent.click(screen.getByRole('button', { name }));
async function start(email = 'trial@example.com') {
  viewer.role = 'admin';
  render(<Access />);
  await click('User management · Preview');
  await click('+ Invite user');
  await userEvent.type(screen.getByLabelText('Full name'), 'Test User');
  await userEvent.type(screen.getByLabelText('Work email'), email);
  await userEvent.selectOptions(screen.getByLabelText('Role'), 'Reviewer');
  await click('Review invitation');
}
async function action(name: string) {
  await click(name + ' trial@example.com');
  await click(name);
}
test.each(['reviewer', 'analyst'])('%s has no directory control', (role) => {
  viewer.role = role;
  render(<Access />);
  expect(screen.queryByText(/User management/)).toBeNull();
});
test.each(['ANALYST@example.com', 'demo@example.org'])('rejects duplicate or non-sample email %s', async (email) => {
  await start(email);
  expect(screen.getByRole('alert')).toBeVisible();
  expect(screen.queryByRole('alertdialog')).toBeNull();
});
test('cancel and review, accept once, suspend and restore locally', async () => {
  await start();
  await click('Cancel');
  expect(screen.queryByRole('alertdialog')).toBeNull();
  await click('Review invitation');
  await click('Create invitation');
  await click('Simulate acceptance trial@example.com');
  await click('Fill sample');
  await click('Activate sample account');
  expect(screen.getByText('Sample account activated')).toBeVisible();
  expect(screen.queryByLabelText('Create password')).toBeNull();
  await click('Back to user management');
  expect(screen.queryByText('Simulate acceptance')).toBeNull();
  await action('Suspend');
  expect(screen.getByText('Suspended', { selector: 'span' })).toBeVisible();
  await action('Reactivate');
  expect(screen.getByText(/3 active/)).toBeVisible();
  expect(write).not.toHaveBeenCalled();
});
test('expired invitations require resend and can be revoked', async () => {
  await start();
  await click('Create invitation');
  await click('Advance 24 hours');
  expect(screen.queryByText('Simulate acceptance')).toBeNull();
  await action('Resend');
  expect(screen.getByText('Simulate acceptance')).toBeVisible();
  await action('Revoke');
  expect(screen.queryByText('trial@example.com')).toBeNull();
  expect(within(screen.getByRole('article')).getByText(/0 pending/)).toBeVisible();
});
test('trial password checks, visibility, cancellation and clearing', async () => {
  await start();
  await click('Create invitation');
  await click('Simulate acceptance trial@example.com');
  const modal = within(screen.getByRole('dialog'));
  expect(modal.getByText('Reviewer')).toBeVisible();
  const first = modal.getByLabelText('Create password'),
    second = modal.getByLabelText('Confirm password');
  const button = modal.getByText('Activate sample account');
  await userEvent.type(first, 'small');
  await userEvent.type(second, 'small');
  expect(button).toBeDisabled();
  await click('Show password');
  expect(first).toHaveAttribute('type', 'text');
  expect(second).toHaveAttribute('type', 'password');
  await click('Fill sample');
  expect(button).toBeEnabled();
  await userEvent.type(second, 'x');
  expect(button).toBeDisabled();
  expect(modal.getByText('Passwords do not match.')).toBeVisible();
  await click('Cancel activation');
  expect(screen.getByText('Pending', { selector: 'span' })).toBeVisible();
  await click('Simulate acceptance trial@example.com');
  expect(screen.getByLabelText('Create password')).toHaveValue('');
  await userEvent.click(screen.getByLabelText('Create password'));
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
});
test('expired preview has no password controls', async () => {
  await start();
  await click('Create invitation');
  await click('Advance 24 hours');
  await click('View expired invitation trial@example.com');
  expect(screen.getByText('Invitation expired')).toBeVisible();
  expect(screen.queryByLabelText('Create password')).toBeNull();
  await click('Back to user management');
  await action('Resend');
  await click('Simulate acceptance trial@example.com');
  expect(screen.getByLabelText('Create password')).toBeVisible();
});
