// Devis validé par Bruno → document client (issues #12 et #14). Le parcours complet depuis\n// une affaire est couvert par devis-assiste.spec.ts.
import { expect, test } from '@playwright/test'

test('un devis validé par Bruno s’ouvre en document client', async ({ page, request }) => {
  const c = await request.post('/api/devis', {
    data: { client: 'M. E2E Document', ville: 'Angers', objet: 'Fenêtres', pre_devis: { lignes: [{ ref_produit: 'KL-BAIE-ALU-02', quantite: 1 }] } },
  })
  expect(c.status()).toBe(201)
  const { numero } = await c.json()
  expect((await request.post(`/api/devis/${numero}/valider`)).ok()).toBeTruthy()

  await page.goto(`/devis/${numero}`)
  await expect(page.getByRole('heading', { level: 1, name: `DEVIS N° ${numero}` })).toBeVisible()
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
