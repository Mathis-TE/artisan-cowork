// Catalogue modifiable par Bruno : la base et le graphe du copilote changent ensemble.
import { expect, test } from '@playwright/test'

const REF = 'PVC-FEN-E2E-01'

test('Bruno ajoute, modifie puis supprime un produit ; le graphe suit', async ({ page, request }) => {
  await request.delete(`/api/produits/${REF}`) // reprise après un essai interrompu
  await page.goto('/partenariats')
  await page.getByRole('button', { name: 'Ajouter un produit' }).click()
  const form = page.getByRole('form', { name: 'Nouveau produit' })
  await form.getByLabel('Référence').fill(REF)
  await form.getByLabel('Catégorie').selectOption('Fenêtres PVC')
  await form.getByLabel('Fournisseur', { exact: true }).selectOption('Deceuninck')
  await form.getByLabel('Désignation').fill('Fenêtre PVC essai')
  await form.getByLabel('Prix d’achat HT (€)').fill('300')
  await form.getByLabel('Coef. de marge').fill('1,5')
  await form.getByLabel('Temps de pose (h)').fill('3')
  await form.getByLabel('Taux horaire pose (€)').fill('55')
  await form.getByLabel(/Uw/).fill('1,1')
  await form.getByRole('button', { name: 'Enregistrer' }).click()
  await expect(page.getByText('Produit ajouté : base et graphe du copilote à jour.')).toBeVisible()
  await expect(page.getByRole('cell', { name: REF, exact: true })).toBeVisible()

  const graphe = await (await request.get(`/api/graphe/produits/${REF}`)).json()
  expect(JSON.stringify(graphe)).toContain('RGE-FEN-01')

  await page.getByRole('button', { name: `Modifier ${REF}` }).click()
  await page.getByRole('form', { name: 'Modifier le produit' }).getByLabel('Prix d’achat HT (€)').fill('320')
  await page.getByRole('button', { name: 'Enregistrer' }).click()
  await expect(page.getByText('Produit modifié : base et graphe du copilote à jour.')).toBeVisible()
  const produits = await (await request.get('/api/produits')).json()
  expect(Number(produits.find((p: { ref: string }) => p.ref === REF).prix_achat_ht)).toBe(320)

  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: `Supprimer ${REF}` }).click()
  await expect(page.getByText(`${REF} supprimé : base et graphe du copilote à jour.`)).toBeVisible()
  expect((await request.get(`/api/graphe/produits/${REF}`)).status()).toBe(404)
})
