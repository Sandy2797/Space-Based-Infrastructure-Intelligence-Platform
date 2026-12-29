import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { expect, test } from 'vitest';
import * as mock from '../api/mock';
import History from '../pages/History';
import Overview from '../pages/Overview';

test('the overview counts the sample cases', async () => {
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  const tile = (await screen.findByText('Open cases')).closest('a')!;
  expect(within(tile).getByText('5')).toBeInTheDocument();
});

test('a dismissed case appears in the history and can be filtered out', async () => {
  await mock.submitDecision('case-0001', { decision: 'dismiss' });
  render(
    <MemoryRouter>
      <History />
    </MemoryRouter>,
  );
  expect(await screen.findByRole('link', { name: 'case-0001' })).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText('Outcome'), 'confirmed_change');
  expect(screen.queryByRole('link', { name: 'case-0001' })).not.toBeInTheDocument();
});
