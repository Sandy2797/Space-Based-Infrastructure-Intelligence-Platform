import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { test, expect, vi } from 'vitest';
import ConfirmAction from '../components/ConfirmAction';
import { pageTitle } from '../branding';
test('tab titles describe the page without an account or case identifier', () => {
  expect(pageTitle('/cases/private-id')).toMatch(/^Case details/);
  expect(pageTitle('/cases/private-id')).not.toContain('private-id');
  expect(pageTitle('/access')).toMatch(/^Administration/);
});
test('confirmation starts on cancel and escape never commits', async () => {
  const onCancel = vi.fn(),
    onConfirm = vi.fn();
  render(
    <ConfirmAction title="Remove access?" onCancel={onCancel} onConfirm={onConfirm} confirmLabel="Remove">
      Review this action
    </ConfirmAction>,
  );
  expect(screen.getByRole('alertdialog')).toHaveAccessibleName('Remove access?');
  expect(screen.getByText('Cancel')).toHaveFocus();
  await userEvent.keyboard('{Escape}');
  expect(onCancel).toHaveBeenCalledTimes(1);
  expect(onConfirm).not.toHaveBeenCalled();
});
test('saving disables both dialog buttons and escape', async () => {
  const onCancel = vi.fn();
  render(
    <ConfirmAction busy title="Save?" onCancel={onCancel} onConfirm={vi.fn()} confirmLabel="Save">
      Review
    </ConfirmAction>,
  );
  expect(screen.getByText('Cancel')).toBeDisabled();
  expect(screen.getByText('Saving…')).toBeDisabled();
  await userEvent.keyboard('{Escape}');
  expect(onCancel).not.toHaveBeenCalled();
});
