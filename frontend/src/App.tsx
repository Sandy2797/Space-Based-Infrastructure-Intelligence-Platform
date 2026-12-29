import { useEffect } from 'react';
import { pageTitle, platform } from './branding';
import { Link, Route, Routes, useLocation } from 'react-router-dom';
import CaseQueue from './pages/CaseQueue';
import CaseDetail from './pages/CaseDetail';
import Overview from './pages/Overview';
import MapPage from './pages/MapPage';
import History from './pages/History';
import Access from './pages/Access';
import Imagery from './pages/Imagery';
import Profile from './pages/Profile';
import Navigation from './Navigation';
import { useViewer } from './viewer';

export default function App() {
  const { viewer } = useViewer();
  const { search, pathname } = useLocation();
  useEffect(() => {
    document.title = pageTitle(pathname);
    const main = document.getElementById('workspace');
    main?.focus({ preventScroll: true });
    if (document.scrollingElement) document.scrollingElement.scrollTop = 0;
    return () => {
      document.title = platform;
    };
  }, [pathname]);
  return (
    <>
      <Navigation />
      <main id="workspace" tabIndex={-1} className="page">
        <Routes>
          <Route path="/profile" element={<Profile key={viewer.id} />} />
          <Route path="/" element={<Overview />} />
          <Route path="/cases" element={<CaseQueue key={search} />} />
          {viewer.role === 'admin' && <Route path="/imagery" element={<Imagery />} />}
          <Route path="/map" element={<MapPage />} />
          <Route path="/history" element={<History />} />
          {viewer.role === 'admin' && <Route path="/access" element={<Access />} />}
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
