import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, proxy API calls to the Django backend so the dashboard and API share
// an origin (no CORS, JWT in the Authorization header works cleanly).
//
// In production the BACKEND serves the built dashboard same-origin: Django
// returns index.html at / (and for SPA routes), and WhiteNoise serves the
// hashed bundle from /static/ — hence base '/static/' for builds only.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/static/' : '/',
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
}))
