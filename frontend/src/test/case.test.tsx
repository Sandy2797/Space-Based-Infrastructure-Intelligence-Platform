import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { expect, test, vi } from 'vitest';
import CaseDetail from '../pages/CaseDetail';
import * as api from '../api/client';
import { casesToCsv } from '../lib/csv';
import * as mock from '../api/mock';

// This component test renders without ViewerProvider. Use the sample admin directly.
vi.mock('../viewer', () => ({ useViewer: () => ({ viewer: mock.MOCK_VIEWERS[0] }) }));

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

test('case reports and CSV omit restricted permit fields even if supplied', async () => {
  const { items } = await mock.listCases();
  const item = {
    ...items[0],
    permit: {
      ...items[0].permit,
      record_ref: 'PRIVATE-REF-42',
      geometry: { type: 'Point', coordinates: [31.12345678, 30.12345678] },
    },
  };
  const getCase = vi.spyOn(api, 'getCase').mockResolvedValue(item);
  try {
    const { container } = render(
      <MemoryRouter initialEntries={[`/cases/${item.id}`]}>
        <Routes>
          <Route path="/cases/:id" element={<CaseDetail />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText('Permit status')).toBeInTheDocument();
    const csv = casesToCsv([item]);
    expect(csv).toContain('Permit status');
    for (const output of [container.innerHTML, csv]) {
      expect(output).not.toContain('PRIVATE-REF-42');
      expect(output).not.toContain('31.12345678');
    }
  } finally {
    getCase.mockRestore();
  }
});

test('zero raw measurements are preserved and threshold internals stay private', async () => {
  const { items } = await mock.listCases();
  const sample = await mock.getDetection(items[0].detection_id);
  const spy = vi.spyOn(api, 'getDetection').mockResolvedValue({
    ...sample, component_id: 0, pixel_count: 0, area_m2: 0, change_score: 0,
    threshold: { source: 'internal-fixture' },
  });
  try {
    render(<MemoryRouter initialEntries={['/cases/' + items[0].id]}>
      <Routes><Route path="/cases/:id" element={<CaseDetail />} /></Routes>
    </MemoryRouter>);
    expect(await screen.findByText('0 (raw score)')).toBeInTheDocument();
    expect(screen.getByText('0 m²')).toBeInTheDocument();
    expect(screen.getByText('Threshold metadata').nextElementSibling).toHaveTextContent('Supplied');
    expect(screen.queryByText(/internal-fixture/)).toBeNull();
  } finally {
    spy.mockRestore();
  }
});
