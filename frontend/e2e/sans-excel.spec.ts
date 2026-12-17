// Bruno travaille sur la plateforme seule : planning, historique des devis et accords, sans tableur.
import { expect, test } from '@playwright/test'

test('une affaire signée arrive au planning, Bruno planifie puis saisit les heures réelles', async ({ page, request }) => {
  const client = `Mme Planning ${Date.now()}`
  const a = await (await request.post('/api/affaires', { data: { client_nom: client, titre: '1 baie', ville: 'Angers' } })).json()
  const d = await request.post(`/api/affaires/${a.id}/devis`, {
    data: {
      pre_devis: { lignes: [{ ref_produit: 'KL-BAIE-ALU-02', quantite: 1 }] },
      notes_ids: [], objet: 'Baie', contexte: { logement_plus_2ans: true, local_pro: false },
    },
  })
  const { numero } = await d.json()
  await request.patch(`/api/devis/${numero}/statut`, { data: { statut: 'signe' } })
  expect((await (await request.get(`/api/affaires/${a.id}`)).json()).phase).toBe('signe')

  await page.goto('/planning')
  const ligne = page.getByRole('row', { name: new RegExp(client) })
  await ligne.getByRole('button', { name: 'Planifier' }).click()
  const form = page.getByRole('form', { name: 'Modifier la pose' })
  await form.getByLabel('Semaine (vide = à planifier)').fill('S52')
  await form.getByLabel('Jour').fill('lundi')
  await form.getByLabel('Heures réelles (après la pose)').fill('6,5')
  await form.getByRole('button', { name: 'Enregistrer' }).click()
  await expect(page.getByRole('heading', { name: 'Semaine S52' })).toBeVisible()
  await expect(page.getByRole('row', { name: new RegExp(client) })).toContainText('6,5 h')
})

test("l'historique du tableur de suivi est dans la plateforme", async ({ page }) => {
  await page.goto('/devis/D2026-001')
  await expect(page.getByText('Devis repris de l’ancien tableur de suivi')).toBeVisible()
  await expect(page.getByText('Mme Pasquier').first()).toBeVisible()
})

test('Bruno renégocie un accord ; la remise suit', async ({ page, request }) => {
  const accords = await (await request.get('/api/accords')).json()
  const dec = accords.find((x: { fournisseur: string }) => x.fournisseur === 'Deceuninck')
  try {
    await page.goto('/partenariats')
    await page.getByRole('button', { name: "Modifier l'accord Deceuninck" }).click()
    const form = page.getByRole('form', { name: "Modifier l'accord" })
    await form.getByLabel('Remise (%)').fill('11')
    await form.getByLabel('Date de fin').fill('2027-06-30')
    await form.getByRole('button', { name: 'Enregistrer' }).click()
    await expect(page.getByText(/Accord Deceuninck mis à jour/)).toBeVisible()
    const apres = (await (await request.get('/api/accords')).json()).find((x: { fournisseur: string }) => x.fournisseur === 'Deceuninck')
    expect(apres.remise_pct).toBe(11)
  } finally {
    await request.put(`/api/accords/${dec.id}`, {
      data: { accord_actif: dec.accord_actif, remise_pct: dec.remise_pct, date_fin: dec.date_fin, note: dec.note ?? '' },
    })
  }
})
