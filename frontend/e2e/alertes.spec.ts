// Alertes calculées par l'API (issue #11).
import { expect, test } from '@playwright/test'

test("l'accord Millet expiré remonte dans les alertes", async ({ page }) => {
  await page.goto('/alertes')
  await expect(page.getByText(/Millet.*expiré/).first()).toBeVisible()
})
