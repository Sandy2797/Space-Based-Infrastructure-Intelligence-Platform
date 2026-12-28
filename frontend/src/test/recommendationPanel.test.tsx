import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { test, expect, vi } from 'vitest';
import { MOCK_CASES } from '../api/mockData';
import RecommendationPanel from '../components/RecommendationPanel';

const rec = MOCK_CASES[2].recommendation;
if (rec.status !== 'ready_for_review') throw new Error('Expected ranked case');
test('preserves action order, reasons, close calls and engine factors', async () => {
  render(<RecommendationPanel recommendation={rec} finished={false} busy={false} />);
  const rows = within(screen.getByRole('list', { name: 'Ranked actions' })).getAllByRole('listitem');
  expect(rows).toHaveLength(4);
  expect(rows[0]).toHaveTextContent(rec.ranked_actions[0].reason);
  expect(rows[1]).toHaveTextContent('0.60');
  expect(screen.getByText('Close call')).toBeVisible();
  expect(screen.getByText('No forecast context')).toBeVisible();
  await userEvent.click(screen.getByText('Scoring factors'));
  expect(screen.getByText('Uncertainty').nextElementSibling).toHaveTextContent('0.75');
});
test('keeps negative scores and hides recompute for finished cases', () => {
  render(
    <RecommendationPanel
      recommendation={{ ...rec, close_call: false, ranked_actions: [{ ...rec.ranked_actions[0], score: -0.037 }] }}
      finished
      busy={false}
      onRecompute={vi.fn()}
    />,
  );
  expect(screen.getByText('-0.037')).toBeVisible();
  expect(screen.queryByText('Recompute')).toBeNull();
  expect(screen.queryByText('Close call')).toBeNull();
});
test('missing inputs replace the ranking', () => {
  render(<RecommendationPanel recommendation={MOCK_CASES[4].recommendation} finished={false} busy={false} />);
  expect(screen.getByText('confidence')).toBeVisible();
  expect(screen.queryByRole('list', { name: 'Ranked actions' })).toBeNull();
});
test('recompute follows the supplied permission and busy state', async () => {
  const onRecompute = vi.fn();
  const props = { recommendation: rec, finished: false, busy: false };
  const { rerender } = render(<RecommendationPanel {...props} />);
  expect(screen.queryByText('Recompute')).toBeNull();
  rerender(<RecommendationPanel {...props} busy onRecompute={onRecompute} />);
  expect(screen.getByText('Recompute')).toBeDisabled();
  rerender(<RecommendationPanel {...props} onRecompute={onRecompute} />);
  await userEvent.click(screen.getByText('Recompute'));
  expect(onRecompute).toHaveBeenCalledTimes(1);
});

test('explains withheld results without a score', () => {
  render(<RecommendationPanel recommendation={{ status: 'needs_more_information', engine_version: 'test',
    missing: ['confidence', 'current_permit_verification'] }} finished={false} busy={false} />);
  expect(screen.getByText(/ask an analyst/i)).toBeVisible();
  expect(screen.getByText('Permit result needs to be re-checked')).toBeVisible();
  expect(screen.queryByLabelText(/action score/i)).toBeNull();
});
test('shows supplied effort and unrated asset warning', () => {
  render(<RecommendationPanel recommendation={{ ...rec, unrated_asset_in_range: true,
    ranked_actions: [{ ...rec.ranked_actions[0], effort_level: 'medium' }] }} finished={false} busy={false} />);
  expect(screen.getByText('Effort · medium')).toBeVisible();
  expect(screen.getByText(/nearby asset is unrated/i)).toBeVisible();
});
