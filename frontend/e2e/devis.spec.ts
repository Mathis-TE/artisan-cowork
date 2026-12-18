// Pré-devis → validation de Bruno → document client (issues #12 et #14).
import { expect, test } from '@playwright/test'

test('Bruno valide le pré-devis puis ouvre le document client', async ({ page }) => {
  await page.goto('/pre-devis/note-01') // démo note Gaudin ; /pre-devis liste les devis enregistrés
  const valider = page.getByRole('button', { name: 'Valider et enregistrer le devis' })
  await expect(valider).toBeDisabled() // garde-fou : rien sans les contrôles cochés

  const controles = page.locator('.guard__body input[type="checkbox"]')
  await expect(controles.first()).toBeVisible()
  for (const c of await controles.all()) await c.check()
  await expect(valider).toBeEnabled()
  await valider.click()

  await expect(page.getByRole('heading', { name: /Devis D\d{4}-\d+ validé par Bruno/ })).toBeVisible()
  await page.getByRole('link', { name: 'ouvrir le document client' }).click()
  await expect(page.getByRole('heading', { level: 1, name: /^DEVIS N° D\d{4}-\d+$/ })).toBeVisible()
})

test("l'API refuse d'envoyer un devis non validé", async ({ request }) => {
  const c = await request.post('/api/devis', {
    data: { client: 'M. E2E', ville: 'Angers', objet: 'Baie', pre_devis: { lignes: [{ ref_produit: 'KL-BAIE-ALU-02', quantite: 1 }] } },
  })
  expect(c.status()).toBe(201)
  const { numero } = await c.json()
  const envoi = await request.patch(`/api/devis/${numero}/statut`, { data: { statut: 'envoye' } })
  expect(envoi.status()).toBe(409)
})
