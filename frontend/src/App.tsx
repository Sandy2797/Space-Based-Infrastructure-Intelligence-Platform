import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom';
import CaseQueue from './pages/CaseQueue';
import CaseDetail from './pages/CaseDetail';
import Overview from './pages/Overview';
import MapPage from './pages/MapPage';
import History from './pages/History';
import Access from './pages/Access';
import { MOCK_VIEWERS, USE_MOCK } from './api/client';
import { useViewer } from './viewer';

export default function App() {
  const { viewer, setViewer, signOut } = useViewer();
  const { search } = useLocation();
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          Infrastructure Intelligence Platform
        </Link>
        <nav aria-label="Main">
          <NavLink to="/" end>
            Overview
          </NavLink>
          <NavLink to="/cases" end>
            Case queue
          </NavLink>
          <NavLink to="/map">Map</NavLink>
          <NavLink to="/history">History</NavLink>
          {viewer.role === 'admin' && <NavLink to="/access">Access</NavLink>}
        </nav>
        <div className="topbar-right">
          {USE_MOCK && (
            <label className="viewas">
              Viewing as
              <select
                value={viewer.label}
                onChange={(e) => setViewer(MOCK_VIEWERS.find((v) => v.label === e.target.value) ?? MOCK_VIEWERS[0])}
              >
                {MOCK_VIEWERS.map((v) => (
                  <option key={v.label} value={v.label}>
                    {v.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {!USE_MOCK && (
            <>
              <span className="small">
                {viewer.label} ({viewer.role})
              </span>
              <button onClick={signOut}>Sign out</button>
            </>
          )}
          <span className="tag">{USE_MOCK ? 'Sample data' : 'Live backend'}</span>
        </div>
      </header>
      <main className="page">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/cases" element={<CaseQueue key={search} />} />
          <Route path="/map" element={<MapPage />} />
          <Route path="/history" element={<History />} />
          <Route path="/access" element={<Access />} />
          <Route path="/cases/:id" element={<CaseDetail />} />
          <Route
            path="*"
            element={
              <p>
                Page not found. <Link to="/">Back to the overview</Link>
              </p>
            }
          />
        </Routes>
      </main>
    </>
  );
}
