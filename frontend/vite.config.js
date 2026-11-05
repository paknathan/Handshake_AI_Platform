import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The browser calls /api on the dev server's own origin; Vite forwards it to the backend.
// Target: the gateway or the all-in-one backend on 9050 (override with VITE_PROXY_TARGET).
const target = process.env.VITE_PROXY_TARGET ?? 'http://localhost:9050'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 9051,
    proxy: { '/api': { target } },
  },
})
