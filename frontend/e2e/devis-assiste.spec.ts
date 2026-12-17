import { expect, test } from '@playwright/test'

// Parcours principal (issues #29 et #31) : notes de l'affaire -> devis proposé -> questions -> vérification -> PDF.
// Le copilote est coupé (?copilote=false) : le repli sans modèle rend le test rapide et déterministe.

test('Pasquier : générer, répondre aux questions, tout vérifier, valider', async ({ page, request }) => {
  const affaires = await (await request.get('/api/affaires')).json()
  const pasquier = affaires.find((a: { client_nom: string }) => a.client_nom === 'Pasquier')
  await request.patch(`/api/affaires/${pasquier.id}/contexte`, { data: { logement_plus_2ans: null, local_pro: null } })
  await request.patch(`/api/affaires/${pasquier.id}/phase`, { data: { phase: 'visite' } })

  await page.addInitScript(() => {
    window.print = () => {}
  })
  await page.route('**/api/affaires/*/brouillon-devis', (route) =>
    route.continue({ url: `${route.request().url()}?copilote=false` }),
  )

  await page.goto(`/affaires/${pasquier.id}/devis`)
  await expect(page.getByRole('heading', { name: /Devis assisté/ })).toBeVisible()
  await page.getByRole('button', { name: 'Générer le devis' }).click()

  await expect(page.getByText('Extraction simplifiée')).toBeVisible()
  await expect(page.getByRole('cell', { name: /^Fenêtre PVC 2 vantaux/ })).toBeVisible()
  const valider = page.getByRole('button', { name: 'Valider et générer le PDF' })
  await expect(valider).toBeDisabled()
  await expect(page.getByText('Total TTC')).toHaveCount(0)

  await page.getByRole('group', { name: 'Le logement a-t-il plus de 2 ans ?' }).getByLabel('Oui').check()
  await page.getByRole('group', { name: "S'agit-il d'un local professionnel ?" }).getByLabel('Non').check()
  await page.getByRole('button', { name: 'Recalculer' }).click()
  await expect(page.getByText('Total TTC')).toBeVisible()
  await expect(valider).toBeDisabled()

  for (const caseVerifie of await page.getByRole('checkbox', { name: /Vérifié/ }).all()) await caseVerifie.check()
  await expect(valider).toBeEnabled()
  await valider.click()

  await expect(page).toHaveURL(/\/devis\/D[^/]+\?imprimer=1$/)
  await expect(page.getByText('Pasquier').first()).toBeVisible()
  await request.patch(`/api/affaires/${pasquier.id}/phase`, { data: { phase: 'visite' } })
})
