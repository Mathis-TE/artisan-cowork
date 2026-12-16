import { expect, test } from '@playwright/test'

// S'appuie sur les affaires créées au démarrage à partir des notes de chantier (data/05-Notes-de-chantier).

test('le pipeline montre Pasquier en Visite et le déplace en Devis à faire', async ({ page, request }) => {
  const affaires = await (await request.get('/api/affaires')).json()
  const pasquier = affaires.find((a: { client_nom: string }) => a.client_nom === 'Pasquier')
  await request.patch(`/api/affaires/${pasquier.id}/phase`, { data: { phase: 'visite' } })

  await page.goto('/affaires')
  await expect(page.getByRole('heading', { name: 'Pipeline des affaires' })).toBeVisible()
  const carte = page.getByRole('article', { name: /Pasquier/ })
  await expect(carte).toBeVisible()
  await expect(page.getByRole('region', { name: 'Visite' }).getByRole('article', { name: /Pasquier/ })).toBeVisible()

  await carte.getByLabel('Phase').selectOption('devis_a_faire')
  await expect(
    page.getByRole('region', { name: 'Devis à faire' }).getByRole('article', { name: /Pasquier/ }),
  ).toBeVisible()
  await request.patch(`/api/affaires/${pasquier.id}/phase`, { data: { phase: 'visite' } })
})

test('la fiche client permet d’ajouter une note saisie', async ({ page }) => {
  await page.goto('/affaires')
  await page.getByRole('article', { name: /Rouxel/ }).getByRole('link', { name: 'Rouxel' }).click()
  await expect(page.getByRole('heading', { name: 'Rouxel' })).toBeVisible()
  await expect(page.getByText('porte d\'entrée en alu gris')).toBeVisible()

  const texte = `Rappel client ${Date.now()} : préfère un gris anthracite`
  await page.getByLabel('Nouvelle note').fill(texte)
  await page.getByRole('button', { name: 'Ajouter la note' }).click()
  await expect(page.getByText(texte)).toBeVisible()
})
