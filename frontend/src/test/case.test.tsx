import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { expect, test, vi } from 'vitest';
import CaseDetail from '../pages/CaseDetail';
import * as mock from '../api/mock';

// Leaflet cannot draw in the test browser.
vi.mock('../components/Maps', () => ({ DetailMap: () => null }));

test('the case page shows quality warnings and limits the notes', async () => {
  const { items } = await mock.listCases();
  render(
    <MemoryRouter initialEntries={[`/cases/${items[0].id}`]}>
      <Routes>
        <Route path="/cases/:id" element={<CaseDetail />} />
      </Routes>
    </MemoryRouter>,
  );
  expect(await screen.findByText('Quality warnings')).toBeInTheDocument();
  expect(screen.getByLabelText(/Notes/)).toHaveAttribute('maxlength', '2000');
  expect(await screen.findByText(/this case/)).toBeInTheDocument();
});
