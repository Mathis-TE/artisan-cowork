import { defineConfig, devices } from '@playwright/test'

// Tests de bout en bout sur l'application complète (front nginx + API) lancée par docker compose.
//   docker compose up -d --build backend frontend
//   cd frontend && npx playwright test          (E2E_BASE_URL pour viser une autre adresse, ex. l'URL Railway)
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:3000',
    locale: 'fr-FR',
    timezoneId: 'Europe/Paris',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
