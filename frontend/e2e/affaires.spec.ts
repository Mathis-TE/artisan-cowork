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

test('une carte se déplace par glisser-déposer vers une autre phase', async ({ page, request }) => {
  const affaires = await (await request.get('/api/affaires')).json()
  const sci = affaires.find((a: { client_nom: string }) => a.client_nom === 'SCI Tilleuls')
  await request.patch(`/api/affaires/${sci.id}/phase`, { data: { phase: 'visite' } })

  await page.goto('/affaires')
  const carte = page.getByRole('region', { name: 'Visite' }).getByRole('article', { name: /SCI Tilleuls/ })
  // haut de la colonne : elle s'allonge avec le nombre de cartes des autres colonnes
  await carte.dragTo(page.getByRole('region', { name: 'Devis à faire' }), { targetPosition: { x: 40, y: 20 } })
  await expect(
    page.getByRole('region', { name: 'Devis à faire' }).getByRole('article', { name: /SCI Tilleuls/ }),
  ).toBeVisible()
  await expect
    .poll(async () => {
      const apres = await (await request.get('/api/affaires')).json()
      return apres.find((a: { id: number }) => a.id === sci.id).phase
    })
    .toBe('devis_a_faire')
  await request.patch(`/api/affaires/${sci.id}/phase`, { data: { phase: sci.phase } })
})

test('la vue liste montre les affaires dans un tableau filtrable et se retient', async ({ page }) => {
  await page.goto('/affaires')
  await page.getByRole('tab', { name: 'Liste' }).click()
  const tableau = page.getByRole('table', { name: 'Affaires' })
  await expect(tableau.getByRole('row', { name: /Pasquier/ })).toBeVisible()

  await page.getByLabel('Rechercher une affaire').fill('rouxel')
  await expect(tableau.getByRole('row', { name: /Rouxel/ })).toBeVisible()
  await expect(tableau.getByRole('row', { name: /Pasquier/ })).toHaveCount(0)

  await page.reload()
  await expect(page.getByRole('tab', { name: 'Liste' })).toHaveAttribute('aria-selected', 'true')
  await page.getByRole('tab', { name: 'Kanban' }).click()
  await expect(page.getByRole('region', { name: 'Visite' })).toBeVisible()
})

test('seule la colonne Signé affiche un total : celui des devis signés', async ({ page, request }) => {
  const a = await (await request.post('/api/affaires', { data: { client_nom: `Mme Total ${Date.now()}`, titre: '1 baie' } })).json()
  const d = await request.post(`/api/affaires/${a.id}/devis`, {
    data: {
      pre_devis: { lignes: [{ ref_produit: 'KL-BAIE-ALU-02', quantite: 1 }] },
      notes_ids: [],
      contexte: { logement_plus_2ans: true, local_pro: false },
    },
  })
  await request.patch(`/api/devis/${(await d.json()).numero}/statut`, { data: { statut: 'signe' } })

  await page.goto('/affaires')
  await expect(page.getByRole('region', { name: 'Signé' }).getByText(/HT signés/)).toBeVisible()
  // le budget évoqué dans les notes de Pasquier ne doit plus apparaître comme total de la phase
  await expect(page.getByRole('region', { name: 'Visite' }).getByText(/ HT/)).toHaveCount(0)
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

// ---------- Suppression d'une affaire (#48) ----------
async function creerAffaire(request: import('@playwright/test').APIRequestContext, prefixe: string) {
  const nom = `${prefixe} ${Date.now()}`
  const r = await request.post('/api/affaires', { data: { client_nom: nom, titre: 'Fenêtres à supprimer', ville: 'Caen' } })
  expect(r.status()).toBe(201)
  return { nom, affaire: await r.json() }
}

test('on supprime une affaire depuis la fiche client', async ({ page, request }) => {
  const { nom, affaire } = await creerAffaire(request, 'E2E Efface')
  await page.goto(`/clients/${affaire.client_id}`)
  await page.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  // rien n'est supprimé avant la confirmation
  await page.getByRole('button', { name: 'Annuler' }).click()
  expect((await request.get(`/api/affaires/${affaire.id}`)).status()).toBe(200)

  await page.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await page.getByRole('button', { name: 'Confirmer la suppression' }).click()
  await expect(page).toHaveURL(/\/affaires$/)
  await expect(page.getByRole('article', { name: new RegExp(nom) })).toHaveCount(0)
  expect((await request.get(`/api/affaires/${affaire.id}`)).status()).toBe(404)
})

test('la suppression est refusée si le devis est signé', async ({ page, request }) => {
  const { affaire } = await creerAffaire(request, 'E2E Signe')
  const d = await request.post(`/api/affaires/${affaire.id}/devis`, {
    data: {
      pre_devis: { lignes: [{ ref_produit: 'PVC-FEN-CONF-04', quantite: 1 }] },
      notes_ids: [],
      objet: 'Fenêtre',
      contexte: { logement_plus_2ans: true, local_pro: false },
    },
  })
  expect(d.status()).toBe(201)
  const { numero } = await d.json()
  expect((await request.patch(`/api/devis/${numero}/statut`, { data: { statut: 'signe' } })).status()).toBe(200)

  await page.goto(`/clients/${affaire.client_id}`)
  await page.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await page.getByRole('button', { name: 'Confirmer la suppression' }).click()
  await expect(page.getByRole('alert')).toContainText(`Suppression refusée : le devis ${numero} est signé.`)
  expect((await request.get(`/api/affaires/${affaire.id}`)).status()).toBe(200)
  // une nouvelle tentative annulée ne refait pas apparaître l'ancien refus
  await page.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await page.getByRole('button', { name: 'Annuler' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('on supprime une affaire depuis sa carte du kanban', async ({ page, request }) => {
  const { nom, affaire } = await creerAffaire(request, 'E2E Kanban')
  await page.goto('/affaires')
  await page.getByRole('tab', { name: 'Kanban' }).click()
  const carte = page.getByRole('article', { name: new RegExp(nom) })
  await carte.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await carte.getByRole('button', { name: 'Annuler' }).click()
  await expect(carte).toBeVisible()

  await carte.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await carte.getByRole('button', { name: 'Confirmer la suppression' }).click()
  await expect(carte).toHaveCount(0)
  expect((await request.get(`/api/affaires/${affaire.id}`)).status()).toBe(404)
})

test('depuis le kanban, la suppression d’une affaire signée est refusée', async ({ page, request }) => {
  const { nom, affaire } = await creerAffaire(request, 'E2E KanbanSigne')
  const d = await request.post(`/api/affaires/${affaire.id}/devis`, {
    data: {
      pre_devis: { lignes: [{ ref_produit: 'PVC-FEN-CONF-04', quantite: 1 }] },
      notes_ids: [],
      objet: 'Fenêtre',
      contexte: { logement_plus_2ans: true, local_pro: false },
    },
  })
  const { numero } = await d.json()
  expect((await request.patch(`/api/devis/${numero}/statut`, { data: { statut: 'signe' } })).status()).toBe(200)

  await page.goto('/affaires')
  await page.getByRole('tab', { name: 'Kanban' }).click()
  const carte = page.getByRole('article', { name: new RegExp(nom) })
  await carte.getByRole('button', { name: 'Supprimer l’affaire' }).click()
  await carte.getByRole('button', { name: 'Confirmer la suppression' }).click()
  await expect(page.getByRole('alert')).toContainText(`Suppression refusée : le devis ${numero} est signé.`)
  await expect(carte).toBeVisible()
})
