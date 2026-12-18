// Parcours d'acceptation livrés : notes de chantier (issues #29 et #31) et tableau de bord (issue #30).
import { expect, test } from '@playwright/test'

test('note de chantier sélectionnée et pré-devis chiffré (issues #29 et #31)', async ({ page, request }) => {
  const texte = 'Maison de 1985 : salon, baie 240 alu RAL 7016, dépose totale.'
  const creation = await request.post('/api/notes-chantier', {
    data: { client_nom: 'Client E2E note', contenu_brut: texte, utiliser_llm: false },
  })
  expect(creation.status()).toBe(201)
  const { note } = await creation.json()
  await page.goto(`/pre-devis/note-01?note=${note.id}`)
  await expect(page.locator('.note-paper')).toContainText(texte)
  await expect(page.getByText('KL-BAIE-ALU-02').first()).toBeVisible()
  await expect(page.locator('.row-pose')).toContainText('Pose et dépose')
  await expect(page.getByRole('button', { name: /Voir le devis \/ PDF/i })).toBeDisabled()
})

test("tableau de bord alimenté par l'API (issue #30)", async ({ page }) => {
  const reponse = page.waitForResponse('**/api/crm/dashboard')
  await page.goto('/')
  const resultat = await reponse
  expect(resultat.ok()).toBeTruthy()
  const dashboard = await resultat.json()
  await expect(page.locator('.kpi').filter({ hasText: 'Devis en cours' }).locator('.kpi__value')).toHaveText(String(dashboard.en_cours))
})
