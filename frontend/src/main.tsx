import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { ViewerProvider } from './viewer';
import './styles.css';
import './polish.css';
import { installIcon } from './branding';
import ResetPassword, { readResetLink } from './ResetPassword';
import Activation, { readInvitation } from './pages/Activation';
const invitation = readInvitation();
if (invitation) {
  window.addEventListener('hashchange', () => {
    if (location.hash) location.reload();
  });
}
const reset = readResetLink();
installIcon();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    {invitation ? (
      <Activation {...invitation} />
    ) : reset ? (
      <ResetPassword {...reset} />
    ) : (
      <BrowserRouter>
        <ViewerProvider>
          <App />
        </ViewerProvider>
      </BrowserRouter>
    )}
  </React.StrictMode>,
);
