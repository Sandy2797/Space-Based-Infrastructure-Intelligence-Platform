import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { ViewerProvider } from './viewer';
import './styles.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <ViewerProvider>
        <App />
      </ViewerProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
