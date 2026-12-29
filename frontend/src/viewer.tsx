import Login from './Login';
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import {
  MOCK_VIEWERS,
  USE_MOCK,
  fetchMe,
  hasToken,
  logout,
  setMockViewer,
  setSessionExpiredHandler,
} from './api/client';
import type { User, Viewer } from './api/types';

interface ViewerState {
  viewer: Viewer;
  setViewer: (v: Viewer) => void; // sample-data mode only
  signOut: () => void; // live mode only
}

const ViewerContext = createContext<ViewerState>({ viewer: MOCK_VIEWERS[0], setViewer: () => {}, signOut: () => {} });
const fromUser = (u: User): Viewer => ({ id: u.id, role: u.role, email: u.email, label: u.full_name || u.email });

/** Live mode shows the sign-in form in place of the page, so the address is kept for afterwards. */
export function ViewerProvider({ children }: { children: ReactNode }) {
  const [viewer, setViewerState] = useState<Viewer | null>(USE_MOCK ? MOCK_VIEWERS[0] : null);
  const [checking, setChecking] = useState(!USE_MOCK && hasToken());
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (USE_MOCK) return;
    setSessionExpiredHandler(() => {
      setViewerState(null);
      setNotice('Your session has expired. Please sign in again.');
    });
    if (hasToken()) {
      fetchMe()
        .then((u) => setViewerState(fromUser(u)))
        .catch((e: Error) => setNotice(e.message))
        .finally(() => setChecking(false));
    }
  }, []);

  const setViewer = (v: Viewer) => {
    setMockViewer(v); // set before children refetch
    setViewerState(v);
  };
  const signOut = () => {
    logout();
    setNotice(null);
    setViewerState(null);
  };

  if (checking)
    return (
      <p className="page" role="status">
        Checking your session…
      </p>
    );
  if (!viewer)
    return (
      <Login
        notice={notice}
        onSignedIn={(u) => {
          setNotice(null);
          setViewerState(fromUser(u));
        }}
      />
    );
  return <ViewerContext.Provider value={{ viewer, setViewer, signOut }}>{children}</ViewerContext.Provider>;
}

export const useViewer = () => useContext(ViewerContext);
