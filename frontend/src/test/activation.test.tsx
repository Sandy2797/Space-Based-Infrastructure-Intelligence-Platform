import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, test, vi } from 'vitest';
import Activation, { readInvitation } from '../pages/Activation';
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  history.replaceState(null, '', '/');
});
test('disabled and duplicate links cannot open a live form', () => {
  vi.stubEnv('VITE_USE_MOCK', 'false');
  vi.stubEnv('VITE_INVITATIONS', 'false');
  history.replaceState(null, '', '/activate#token=test');
  expect(readInvitation()?.token).toBe('');
  expect(location.hash).toBe('');
  vi.stubEnv('VITE_INVITATIONS', 'true');
  history.replaceState(null, '', '/activate#token=x&token=y');
  render(<Activation {...readInvitation()!} />);
  expect(screen.queryByLabelText('Create password')).toBeNull();
});
test('standalone preview makes no request', async () => {
  const fn = vi.fn();
  vi.stubGlobal('fetch', fn);
  render(<Activation preview token="" />);
  await userEvent.click(screen.getByText('Fill sample'));
  await userEvent.click(screen.getByText('Activate sample account'));
  expect(screen.getByText('Preview complete')).toBeVisible();
  expect(fn).not.toHaveBeenCalled();
});
test.each([
  [201, 'Account activated'],
  [410, 'Invitation unavailable'],
  [429, 'Too many requests'],
  [503, 'could not be confirmed'],
] as const)('activation response %i', async (status, message) => {
  vi.stubEnv('VITE_USE_MOCK', 'false');
  vi.stubEnv('VITE_API_BASE_URL', '/api/v1');
  vi.stubEnv('VITE_INVITATIONS', 'true');
  history.replaceState(null, '', '/activate#token=fixture');
  const fn = vi.fn().mockResolvedValue(new Response('{}', { status, headers: { 'content-type': 'application/json' } }));
  vi.stubGlobal('fetch', fn);
  render(<Activation {...readInvitation()!} />);
  expect(location.hash).toBe('');
  expect(screen.queryByText('Fill sample')).toBeNull();
  const password = 'fictional sample input';
  const u = userEvent.setup();
  await u.type(screen.getByLabelText('Create password'), password);
  await u.type(screen.getByLabelText('Confirm password'), password);
  await u.click(screen.getByText('Activate account'));
  expect(fn).toHaveBeenCalledWith(
    '/api/v1/auth/accept-invitation',
    expect.objectContaining({
      credentials: 'omit',
      method: 'POST',
      body: JSON.stringify({ token: 'fixture', password, password_confirmation: password }),
    }),
  );
  expect(await screen.findByText(new RegExp(message))).toBeVisible();
});
