// Comptabilité, planning des poses et tableau de bord lus depuis l'API (issue #30).
import { expect, test } from '@playwright/test'

test('la comptabilité affiche la synthèse chargée', async ({ page }) => {
  const reponse = page.waitForResponse('**/api/comptabilite/synthese')
  await page.goto('/comptabilite')
  expect((await reponse).ok()).toBeTruthy()
  await expect(page.getByText('Facturé clients 2026 (HT)')).toBeVisible()
  await expect(page.getByText(/\d+ écritures en base/)).toBeVisible()
})

test('le planning affiche des poses', async ({ page }) => {
  const reponse = page.waitForResponse('**/api/crm/planning')
  await page.goto('/planning')
  expect((await reponse).ok()).toBeTruthy()
  await expect(page.getByText(/\d+ terminées/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Écart par ouvrage' })).toBeVisible()
})

test("le tableau de bord lit les affaires de l'API", async ({ page }) => {
  const reponse = page.waitForResponse((r) => r.url().endsWith('/api/affaires'))
  await page.goto('/')
  expect((await reponse).ok()).toBeTruthy()
  await expect(page.getByText('Affaires en cours')).toBeVisible()
})
