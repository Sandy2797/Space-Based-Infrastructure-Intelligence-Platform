import { Link, Route, Routes } from 'react-router-dom';
import CaseQueue from './pages/CaseQueue';
import CaseDetail from './pages/CaseDetail';
import { USE_MOCK } from './api/client';

export default function App() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          Infrastructure Intelligence Platform
        </Link>
        {USE_MOCK && <span className="tag">Sample data</span>}
      </header>
      <main className="page">
        <Routes>
          <Route path="/" element={<CaseQueue />} />
          <Route path="/cases/:id" element={<CaseDetail />} />
          <Route path="*" element={<p>Page not found. <Link to="/">Back to the case queue</Link></p>} />
        </Routes>
      </main>
    </>
  );
}
