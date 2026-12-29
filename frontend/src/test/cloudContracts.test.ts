import { afterEach, expect, test, vi } from 'vitest';
import { changePassword, hasToken, listEmployees, login, logout, setEmployeeStatus } from '../api/live';
import { forecastText } from '../lib/forecast';

afterEach(() => { logout(); vi.unstubAllGlobals(); });

test('profile and directory use the shared routes and revoke the current session', async () => {
  const send = vi.fn()
    .mockResolvedValueOnce(Response.json({ access_token: 'sample', user: { id: 'self' } }))
    .mockResolvedValueOnce(Response.json(Array.from({ length: 200 }, (_, i) => ({ id: String(i) }))))
    .mockResolvedValueOnce(Response.json([{ id: 'last' }]))
    .mockResolvedValueOnce(Response.json({ status: 'active' }))
    .mockResolvedValueOnce(Response.json({ message: 'changed' }));
  vi.stubGlobal('fetch', send);
  await login('example@example.com', 'synthetic');
  expect(await listEmployees()).toHaveLength(201);
  expect(send.mock.calls[2][0]).toMatch(/users\/directory\?limit=200&offset=200$/);
  await setEmployeeStatus('last', 'active');
  expect(send.mock.calls[3][0]).toMatch(/users\/last\/status$/);
  await expect(changePassword('current', 'next', 'wrong')).rejects.toThrow();
  expect(send).toHaveBeenCalledTimes(4);
  await changePassword('current', 'next', 'next');
  expect(send.mock.calls[4][0]).toMatch(/auth\/password\/change$/);
  expect(JSON.parse(send.mock.calls[4][1].body)).toEqual({ current_password: 'current', new_password: 'next' });
  expect(hasToken()).toBe(false);
});

test('forecast labels preserve the supplied model and support earlier records', () => {
  const value = { risk: 0.3, window_days: 45, uncertainty: 0.5 };
  expect(forecastText(value)).not.toContain('Model');
  expect(forecastText({ ...value, model_version: 'synthetic-v1' })).toContain('synthetic-v1');
});
