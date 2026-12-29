import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 127.0.0.1, not "localhost": Node can resolve localhost to IPv6, where uvicorn is not listening.
// In dev, /api is proxied to Sandy's FastAPI server, so the browser sees one origin
// and CORS is not needed locally. Deployed builds still need CORS or a shared origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.BACKEND_URL ?? 'http://127.0.0.1:8000', changeOrigin: true } },
  },
});
