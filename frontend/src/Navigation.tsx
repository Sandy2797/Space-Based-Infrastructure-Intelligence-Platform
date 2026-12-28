import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { MOCK_VIEWERS, USE_MOCK } from './api/client';
import { useViewer } from './viewer';
import logo from './assets/Logo.webp';
import './navigation.css';

const links = [
  ['/', 'Overview', 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  ['/cases', 'Case queue', 'M3 5h7l2 3h9v12H3zM3 11h18'],
  ['/map', 'GIS map', 'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16'],
  ['/imagery', 'Satellite imagery', 'M3 4h18v16H3zM3 16l5-5 4 4 3-3 6 6M15 8h1'],
  ['/history', 'History', 'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2'],
  ['/access', 'Administration', 'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5'],
];
function Icon({ d }: { d: string }) {
  return (
    <svg
      aria-hidden="true"
      width="19"
      height="19"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={d} />
    </svg>
  );
}

export default function Navigation() {
  const { viewer, setViewer, signOut } = useViewer();
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const location = useLocation();
  useEffect(() => setOpen(false), [location]);
  function close() {
    setOpen(false);
    document.getElementById('workspace')?.focus();
  }
  return (
    <header
      className="sb-header"
      data-open={open}
      onKeyDown={(e) => {
        if (open && e.key === 'Escape') {
          setOpen(false);
          toggle.current?.focus();
        }
      }}
    >
      <a className="sb-skip" href="#workspace">
        Skip to content
      </a>
      <div className="sb-row">
        <Link className="sb-logo" to="/" onClick={close}>
          <img src={logo} alt="Space-Based Infrastructure Intelligence Platform" />
        </Link>
        {(USE_MOCK || import.meta.env.DEV) && (
          <span className="sb-mode" data-sample={USE_MOCK}>
            {USE_MOCK ? 'Sample data' : 'Live backend'}
          </span>
        )}
        <button
          className="sb-toggle"
          type="button"
          ref={toggle}
          aria-expanded={open}
          aria-controls="sb-links sb-profile"
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen(!open)}
        >
          <Icon d={open ? 'M5 5l14 14M5 19L19 5' : 'M3 5h18M3 12h18M3 19h18'} />
        </button>
        <div id="sb-profile" className="sb-profile">
          {USE_MOCK ? (
            <>
              <NavLink className="sb-account" to="/profile" onClick={close}>
                My profile
              </NavLink>
              <label>
                Viewing as
                <select
                  value={viewer.label}
                  onChange={(e) => setViewer(MOCK_VIEWERS.find((v) => v.label === e.target.value) ?? MOCK_VIEWERS[0])}
                >
                  {MOCK_VIEWERS.map((v) => (
                    <option key={v.id}>{v.label}</option>
                  ))}
                </select>
              </label>
            </>
          ) : (
            <>
              <NavLink className="sb-account" to="/profile" onClick={close} aria-label="My profile" title="My profile">
                <span className="sb-avatar" aria-hidden="true">
                  {viewer.label
                    .trim()
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((x) => x[0])
                    .join('')
                    .toUpperCase()}
                </span>
                <div className="sb-identity">
                  <strong title={viewer.label}>{viewer.label}</strong>
                  <span>{viewer.role === 'admin' ? 'Administrator' : viewer.role}</span>
                </div>
              </NavLink>
              <button type="button" onClick={signOut}>
                <Icon d="M10 3H3v18h7M9 12h12m-5-5 5 5-5 5" />
                Sign out
              </button>
            </>
          )}
        </div>
      </div>
      <div className="sb-strip" id="sb-links">
        <nav aria-label="Main">
          {links
            .filter(([url]) => !['/access', '/imagery'].includes(url) || viewer.role === 'admin')
            .map(([url, label, path]) => (
              <NavLink key={url} to={url} end={url === '/'} onClick={close}>
                <Icon d={path} />
                {label}
              </NavLink>
            ))}
        </nav>
      </div>
    </header>
  );
}
