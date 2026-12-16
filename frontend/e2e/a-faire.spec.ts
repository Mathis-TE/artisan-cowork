// Parcours encore à livrer (colonne « À faire » du tableau). test.fixme : signalés dans le rapport,
// sans faire échouer la CI. Retirer le fixme quand la tâche est livrée.
import { expect, test } from '@playwright/test'

test.fixme('note de chantier vers pré-devis validé puis PDF (issues #29 et #31)', async ({ page }) => {
  await page.goto('/pre-devis')
  await page.getByRole('textbox', { name: /note/i }).fill('Mme Gaudin : remplacer la baie du salon, maison de 1985.')
  await page.getByRole('button', { name: /extraire/i }).click()
  await expect(page.getByText('KL-BAIE')).toBeVisible()
  await expect(page.getByRole('link', { name: /PDF/ })).toBeVisible()
})

test.fixme("tableau de bord alimenté par l'API (issue #30)", async ({ page }) => {
  const reponse = page.waitForResponse('**/api/dashboard')
  await page.goto('/')
  expect((await reponse).ok()).toBeTruthy()
})
