import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, test, vi, afterEach } from 'vitest';
import SatelliteEvidence from '../components/SatelliteEvidence';
import { getPreview } from '../api/client';
vi.mock('../api/client', () => ({
  getImage: async () => ({
    provider: 'Test sensor',
    acquired_at: '2026-11-01T12:00:00Z',
    width: 512,
    height: 512,
    file_reference: 'private/source.tif',
  }),
  getPreview: vi.fn(),
}));
afterEach(() => {
  vi.unstubAllGlobals();
});
test('unavailable preview keeps the metadata and supports retry without exposing a storage reference', async () => {
  const revoke = vi.fn();
  vi.stubGlobal('URL', { createObjectURL: () => 'blob:test', revokeObjectURL: revoke });
  vi.mocked(getPreview)
    .mockRejectedValueOnce(new Error('missing'))
    .mockResolvedValueOnce(new Blob([], { type: 'image/png' }));
  const { container, unmount } = render(<SatelliteEvidence caseId="abc" imageId={1} side="before" />);
  expect(await screen.findByText('Picture not available')).toBeInTheDocument();
  expect(screen.getByText('Test sensor')).toBeInTheDocument();
  expect(container.innerHTML).not.toContain('private/source.tif');
  await userEvent.click(screen.getByText('Retry'));
  expect(await screen.findByAltText('Before satellite image')).toHaveAttribute('src', 'blob:test');
  expect(getPreview).toHaveBeenLastCalledWith('abc', 'before', expect.any(AbortSignal));
  unmount();
  expect(revoke).toHaveBeenCalledWith('blob:test');
});
test('leaving a case cancels the pending preview', () => {
  vi.mocked(getPreview).mockReturnValueOnce(new Promise(() => {}));
  const { unmount } = render(<SatelliteEvidence caseId="abc" imageId={2} side="after" />);
  expect(screen.getByRole('status')).toHaveTextContent('Loading preview');
  const signal = vi.mocked(getPreview).mock.calls.slice(-1)[0]?.[2];
  unmount();
  expect(signal?.aborted).toBe(true);
});
