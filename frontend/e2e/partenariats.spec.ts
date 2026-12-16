// Référentiel et accords lus depuis l'API (issues #9 et #13).
import { expect, test } from '@playwright/test'

test('le catalogue affiche les produits du référentiel', async ({ page }) => {
  await page.goto('/partenariats')
  await expect(page.getByText('KL-BAIE-ALU-02').first()).toBeVisible()
  await expect(page.getByText('Millet').first()).toBeVisible()
})
