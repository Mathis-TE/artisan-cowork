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
})
