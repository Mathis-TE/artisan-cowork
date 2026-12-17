import { expect, test } from '@playwright/test'

// Bruno modifie le devis proposé (quantité, prix, ligne ajoutée ou retirée) ; le moteur recalcule, et une relance du
// copilote garde ses modifications. Le copilote est coupé (?copilote=false) : test rapide et déterministe.
// Aucun devis n'est validé : la base de démo n'est pas modifiée.

test('Pasquier : modifier les lignes puis relancer le copilote', async ({ page, request }) => {
  const affaires = await (await request.get('/api/affaires')).json()
  const pasquier = affaires.find((a: { client_nom: string }) => a.client_nom === 'Pasquier')
  await page.route('**/api/affaires/*/brouillon-devis', (route) =>
    route.continue({ url: `${route.request().url()}?copilote=false` }),
  )

  await page.goto(`/affaires/${pasquier.id}/devis`)
  await page.getByRole('button', { name: 'Générer le devis' }).click()
  const fenetre = page.getByRole('cell', { name: /^Fenêtre PVC 2 vantaux/ })
  await expect(fenetre).toBeVisible()
  await expect(page.getByText(/\/api\//)).toHaveCount(0) // plus de mention technique d'API

  await page.getByRole('button', { name: 'Modifier les lignes' }).click()
  await page.getByLabel(/^Quantité : Fenêtre PVC 2 vantaux/).fill('2')
  await page.getByLabel(/^Prix unitaire HT : Fenêtre PVC 2 vantaux/).fill('500')
  const choix = page.getByLabel('Ajouter un produit du catalogue')
  const option = choix.locator('option').nth(1)
  const nomAjoute = ((await option.textContent()) ?? '').replace(/ \(.*\)$/, '')
  await choix.selectOption({ index: 1 })
  await page.getByRole('button', { name: 'Ajouter', exact: true }).click()
  await page.getByRole('button', { name: 'Enregistrer et recalculer' }).click()

  const ligne = page.getByRole('row').filter({ has: fenetre })
  await expect(ligne.getByRole('cell').nth(1)).toHaveText('2')
  await expect(ligne).toContainText('500,00')
  await expect(ligne).toContainText('1 000,00')
  await expect(ligne).toContainText('catalogue :')
  await expect(page.getByText('Ajoutée par Bruno')).toBeVisible()
  await expect(page.getByRole('cell', { name: new RegExp(`^${nomAjoute.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`) })).toBeVisible()

  // le copilote relit les notes : les modifications de Bruno restent
  await page.getByRole('button', { name: 'Relancer le copilote' }).first().click()
  await expect(page.getByText('Ajoutée par Bruno')).toBeVisible()
  await expect(ligne).toContainText('1 000,00')
  await page.screenshot({ path: 'test-results/devis-modifie.png', fullPage: true })
})
