import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { parseReview } from '../lib/assetReview';
import AssetReview from '../pages/AssetReview';

const viewer = vi.hoisted(() => ({ role: 'admin', label: 'Test reviewer' }));
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer }) }));
const site = {
  id: 'node/1', names: ['Sample', 'مثال'], kind: 'school', initial: 'Held',
  geometry: { type: 'Point', coordinates: [31.7, 30] }, warnings: ['Check name'], note: 'Fixture',
};
const review = {
  format: 'area9-review-v1', snapshot: 'a'.repeat(64), asOf: '2026-01-01', sites: [site], history: [],
};

it.each([
  { sites: [site, site] },
  { sites: [{ ...site, geometry: { type: 'Point', coordinates: [0, 0] } }] },
  { sites: [{ ...site, initial: 'Approved' }] },
  { history: [{ id: site.id, status: 'Approved', evidence: ' ', reviewer: 'Review', at: review.asOf }] },
  { history: [{ id: 'node/2', status: 'Held', evidence: 'Reason', reviewer: 'Review', at: review.asOf }] },
  { snapshot: 'missing' },
])('rejects invalid input %#', (change) => {
  expect(() => parseReview(JSON.stringify({ ...review, ...change }))).toThrow();
});

it('hides review from analysts', () => {
  viewer.role = 'analyst';
  try {
    expect(render(<AssetReview active={false} />).container.childElementCount).toBe(0);
  } finally {
    viewer.role = 'admin';
  }
});

it('requires evidence and keeps the initial decision visible alongside draft history', async () => {
  render(<AssetReview active={false} />);
  const file = new File([], 'review.json');
  Object.defineProperty(file, 'text', { value: async () => JSON.stringify(review) });
  fireEvent.change(screen.getByLabelText('Review JSON'), { target: { files: [file] } });
  fireEvent.change(await screen.findByLabelText('Draft decision'), { target: { value: 'Approved' } });
  const submit = screen.getByRole('button', { name: /Record decision for/ });
  const reason = screen.getByLabelText('Evidence or reason');
  fireEvent.change(reason, { target: { value: '   ' } });
  expect(submit).toBeDisabled();
  fireEvent.change(reason, { target: { value: 'Test evidence' } });
  fireEvent.click(submit);
  expect(screen.getByText('Test evidence')).toBeInTheDocument();
  expect(screen.getByText('Original review')).toBeInTheDocument();
  expect(screen.getByText('Test reviewer')).toBeInTheDocument();
});
