import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { expect, test } from 'vitest';
import Navigation from '../Navigation';
import { ViewerProvider } from '../viewer';
function show() {
  render(
    <MemoryRouter initialEntries={['/cases/example']}>
      <ViewerProvider>
        <Navigation />
      </ViewerProvider>
    </MemoryRouter>,
  );
}
test('case details highlight the queue and only admins see administration', async () => {
  show();
  expect(screen.getByText('Case queue')).toHaveAttribute('aria-current', 'page');
  expect(screen.getByText('Administration')).toBeInTheDocument();
  const user = userEvent.setup();
  for (const name of ['Analyst', 'Reviewer A']) {
    await user.selectOptions(screen.getByLabelText('Viewing as'), name);
    expect(screen.queryByText('Administration')).toBeNull();
  }
});
test('Escape returns focus to menu and selecting a page closes it', async () => {
  show();
  const user = userEvent.setup();
  const menu = screen.getByLabelText('Open menu');
  await user.click(menu);
  expect(menu).toHaveAttribute('aria-expanded', 'true');
  await user.keyboard('{Escape}');
  expect(menu).toHaveFocus();
  expect(menu).toHaveAttribute('aria-expanded', 'false');
  await user.click(menu);
  await user.click(screen.getByText('History'));
  expect(menu).toHaveAttribute('aria-expanded', 'false');
  expect(screen.getByText('History')).toHaveAttribute('aria-current', 'page');
});
