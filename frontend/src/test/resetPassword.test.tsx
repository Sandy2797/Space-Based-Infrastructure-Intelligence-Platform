import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, test, vi } from 'vitest';
import ResetPassword, { readResetLink } from '../ResetPassword';
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  history.replaceState(null, '', '/');
});
test('reads the fragment once and removes it before rendering', () => {
  vi.stubEnv('VITE_USE_MOCK', 'false');
  vi.stubEnv('VITE_PASSWORD_RECOVERY', 'true');
  history.replaceState(null, '', '/reset-password#token=sample');
  expect(readResetLink()?.token).toBe('sample');
  expect(location.hash).toBe('');
  expect(readResetLink()?.token).toBe('');
});
test('reads a PR #28 email link once and clears the URL', () => {
  vi.stubEnv('VITE_USE_MOCK', 'false');
  vi.stubEnv('VITE_PASSWORD_RECOVERY', 'true');
  history.replaceState(null, '', '/reset-password?token=sample');
  expect(readResetLink()?.token).toBe('sample');
  expect(location.search).toBe('');
  expect(readResetLink()?.token).toBe('');
});
test('ambiguous links cannot select a token', () => {
  vi.stubEnv('VITE_USE_MOCK', 'false');
  vi.stubEnv('VITE_PASSWORD_RECOVERY', 'true');
  history.replaceState(null, '', '/reset-password?token=one#token=two');
  expect(readResetLink()?.token).toBe('');
  expect(location.href).toMatch(/\/reset-password$/);
});
test('disabled recovery cannot submit', () => {
  vi.stubEnv('VITE_PASSWORD_RECOVERY', 'false');
  history.replaceState(null, '', '/reset-password#token=sample');
  render(<ResetPassword {...readResetLink()!} />);
  expect(screen.getByRole('alert')).toBeVisible();
  expect(screen.queryByLabelText('New password')).toBeNull();
});
const sample = 'A fictional test input';
async function start(preview = false) {
  const user = userEvent.setup();
  render(<ResetPassword token={preview ? '' : 'sample'} preview={preview} />);
  await user.type(screen.getByLabelText('New password'), sample);
  await user.type(screen.getByLabelText('Confirm new password'), sample);
  return user;
}
test('preview rejects mismatches and never sends a request', async () => {
  const fn = vi.fn();
  vi.stubGlobal('fetch', fn);
  const user = await start(true);
  await user.type(screen.getByLabelText('Confirm new password'), 'x');
  await user.click(screen.getByText('Try preview'));
  expect(screen.getByRole('alert')).toHaveTextContent('do not match');
  await user.type(screen.getByLabelText('Confirm new password'), '{Backspace}');
  await user.click(screen.getByText('Try preview'));
  expect(screen.getByText('Preview complete')).toBeVisible();
  expect(fn).not.toHaveBeenCalled();
});
test('sends the confirmation contract and clears the form after success', async () => {
  vi.stubEnv('VITE_API_BASE_URL', '/api/v1');
  const fn = vi.fn().mockResolvedValue(Response.json({ message: 'Success' }, { status: 200 }));
  vi.stubGlobal('fetch', fn);
  const user = await start();
  await user.click(screen.getByText('Reset password'));
  expect(fn).toHaveBeenCalledWith(
    '/api/v1/auth/password-reset/confirm',
    expect.objectContaining({
      method: 'POST',
      credentials: 'omit',
      body: JSON.stringify({ token: 'sample', new_password: sample }),
    }),
  );
  expect(await screen.findByText('Password updated')).toBeVisible();
  expect(screen.queryByLabelText('New password')).toBeNull();
});
test.each([
  [400, 'Reset link unavailable'],
  [410, 'Reset link unavailable'],
  [429, 'Too many requests'],
  [503, 'could not verify'],
] as const)('handles %i', async (code, message) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('internal', { status: code })));
  const user = await start();
  await user.click(screen.getByText('Reset password'));
  expect(await screen.findByText(new RegExp(message))).toBeVisible();
});
