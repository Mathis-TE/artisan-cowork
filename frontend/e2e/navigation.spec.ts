// Navigation et liaison front ↔ API (issues #13, #16 et #32).
import { expect, test } from '@playwright/test'

test("le front joint l'API à travers nginx", async ({ page, request }) => {
  expect((await request.get('/api/health')).ok()).toBeTruthy()
  // la page elle-même appelle l'API à travers nginx (l'indicateur « API connectée » n'existe plus depuis la refonte)
  const appelApi = page.waitForResponse((r) => new URL(r.url()).pathname.startsWith('/api/') && r.ok())
  await page.goto('/')
  await appelApi
  await expect(page.getByRole('heading', { name: 'Bonjour Bruno' })).toBeVisible()
})

const pages = [
  { lien: 'Affaires', titre: 'Pipeline des affaires' },
  { lien: 'Tableau de bord', titre: 'Bonjour Bruno' },
  { lien: 'Devis', titre: 'Devis enregistrés' },
  { lien: 'Factures fournisseurs', titre: 'Factures fournisseurs' },
  { lien: 'Question au référentiel', titre: 'Demandez au copilote' },
  { lien: 'Référentiel & partenaires', titre: 'Fournisseurs, accords et catalogue' },
  { lien: 'Comptabilité', titre: "Entrées et sorties d'argent" },
  { lien: 'Planning des poses', titre: 'Planning des poses' },
  { lien: 'Alertes & brief', titre: 'Ce qui mérite votre attention' },
]

test('chaque page du menu s’ouvre sans erreur', async ({ page }) => {
  const erreurs: string[] = []
  page.on('pageerror', (e) => erreurs.push(e.message))
  await page.goto('/')
  const menu = page.getByRole('navigation', { name: 'Navigation principale' })
  for (const { lien, titre } of pages) {
    await menu.getByRole('link', { name: new RegExp(`^${lien}`) }).click()
    await expect(page.getByRole('heading', { name: titre })).toBeVisible()
  }
  expect(erreurs).toEqual([])
})

test('la charte graphique n’est plus dans l’interface (issue #52)', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Charte graphique' })).toHaveCount(0)
  await page.goto('/charte')
  await expect(page.getByRole('heading', { name: 'Les couleurs des Ateliers Michel' })).toHaveCount(0)
})

test('une route inconnue renvoie l’application (repli nginx)', async ({ request }) => {
  const r = await request.get('/une/route/inconnue')
  expect(r.ok()).toBeTruthy()
  expect(await r.text()).toContain('<div id="root">')
})
