import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, test, vi } from 'vitest';
import Login from '../Login';

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
async function start(mock = false) {
  vi.stubEnv('VITE_USE_MOCK', String(mock));
  vi.stubEnv('VITE_PASSWORD_RECOVERY', 'true');
  vi.stubEnv('VITE_API_BASE_URL', '/api/v1');
  const user = userEvent.setup();
  render(<Login notice={null} onSignedIn={vi.fn()} />);
  await user.click(screen.getByText('Forgot password?'));
  return user;
}
test('mock mode keeps manual support even with the flag enabled', async () => {
  await start(true);
  expect(screen.queryByText('Send reset link')).toBeNull();
  expect(screen.getByText('Copy request')).toBeVisible();
});
test('only the email is sent and the response stays generic', async () => {
  const fn = vi.fn().mockResolvedValue(new Response('private detail', { status: 202 }));
  vi.stubGlobal('fetch', fn);
  const user = await start();
  await user.type(screen.getByLabelText('Email address'), 'demo@example.com');
  await user.click(screen.getByText('Send reset link'));
  expect(fn).toHaveBeenCalledWith(
    '/api/v1/auth/password-reset/request',
    expect.objectContaining({
      method: 'POST',
      credentials: 'omit',
      body: JSON.stringify({ email: 'demo@example.com' }),
    }),
  );
  expect(await screen.findByText(/If an account is eligible/)).toBeVisible();
  expect(screen.queryByText('private detail')).toBeNull();
  await user.click(screen.getByText('Back to sign in'));
  expect(screen.getByLabelText('Email address')).toHaveValue('demo@example.com');
});
test('handles throttling and an unavailable endpoint without displaying server details', async () => {
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockResolvedValueOnce(new Response('private', { status: 429 }))
      .mockResolvedValueOnce(new Response('private', { status: 404 })),
  );
  const user = await start();
  await user.type(screen.getByLabelText('Email address'), 'demo@example.com');
  await user.click(screen.getByText('Send reset link'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many requests');
  await user.click(screen.getByText('Send reset link'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach');
});
