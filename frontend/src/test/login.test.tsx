import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, test, vi } from 'vitest';
import Login from '../Login';
import { login } from '../api/client';
vi.mock('../api/client', () => ({ login: vi.fn() }));

test('password visibility and recovery keep email but clear password', async () => {
  const user = userEvent.setup();
  render(<Login notice={null} onSignedIn={vi.fn()} />);
  await user.type(screen.getByLabelText('Email address'), 'demo@example.com');
  await user.type(screen.getByLabelText('Password'), 'example');
  await user.click(screen.getByLabelText('Show password'));
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
  await user.click(screen.getByText('Forgot password?'));
  await user.click(screen.getByText('Copy request'));
  expect(await navigator.clipboard.readText()).toContain('verify my identity');
  await user.click(screen.getByText('Back to sign in'));
  expect(screen.getByLabelText('Email address')).toHaveValue('demo@example.com');
  expect(screen.getByLabelText('Password')).toHaveValue('');
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
});
test('expired session, failed sign-in and retry', async () => {
  const user = userEvent.setup();
  const onSignedIn = vi.fn();
  const account = {
    id: '1',
    email: 'demo@example.com',
    full_name: 'Demo',
    role: 'reviewer' as const,
    status: 'active',
  };
  vi.mocked(login).mockRejectedValueOnce(new Error('Try again')).mockResolvedValueOnce(account);
  render(<Login notice="Session expired" onSignedIn={onSignedIn} />);
  expect(screen.getByRole('status')).toHaveTextContent('Session expired');
  await user.type(screen.getByLabelText('Email address'), account.email);
  await user.type(screen.getByLabelText('Password'), 'example{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('Try again');
  await user.click(screen.getByText('Sign in'));
  expect(onSignedIn).toHaveBeenCalledWith(account);
});
