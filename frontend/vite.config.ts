/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// En développement (npm run dev), /api est relayé vers l'API lancée en local.
// Dans Docker, c'est nginx qui fait ce relais (voir nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  // Tests unitaires (npm test). Les tests de bout en bout Playwright sont dans e2e/.
  test: {
    include: ['src/**/*.test.ts'],
  },
})
