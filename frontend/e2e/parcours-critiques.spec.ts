import { expect, test } from '@playwright/test'

const BASE_PRE_DEVIS_PAYLOAD = {
  lignes: [
    {
      ref_produit: 'KL-BAIE-ALU-02',
      quantite: 1,
      majorations: ['MAJ-CHNT-DEPOSE-07'],
    },
    {
      ref_produit: 'PVC-FEN-CONF-04',
      quantite: 1,
    },
    {
      ref_produit: 'VR-ELEC-SOMFY-09',
      quantite: 3,
    },
  ],
  majorations_chantier: [],
  logement_plus_2ans: true,
  local_pro: false,
}

test.describe('Parcours critiques CDCF §5.2 — Copilote Ateliers Michel', () => {
  // À réécrire pour l'interface de la PR 47 : ces parcours visaient le modèle Chantier de main (non repris).
  test.fixme('Parcours 1 : Note de chantier → Pré-devis → Validation Bruno → Document Devis / PDF', async ({ page }) => {
    await page.goto('/pre-devis/note-01')

    // 1. La note de chantier et le chiffrage déterministe s'affichent
    await expect(page.getByText('visite Gaudin 14/10')).toBeVisible()
    await expect(page.getByRole('heading', { name: /M\. et Mme Gaudin/i })).toBeVisible()

    // Vérification des lignes produits et de la ligne "Pose et dépose"
    await expect(page.locator('.row-pose')).toBeVisible({ timeout: 15_000 })
    await expect(page.locator('.row-pose')).toContainText('Pose et dépose')
    await expect(page.getByText('KL-BAIE-ALU-02').first()).toBeVisible()

    // Vérification des mentions obligatoires RGE / TVA
    await expect(page.getByRole('heading', { name: /Mentions obligatoires du devis/i })).toBeVisible()
    await expect(page.locator('.mentions')).toContainText(/RGE|TVA|attestation/i)

    // Vérification du Total TTC calculé
    const totauxCard = page.locator('.totals')
    await expect(totauxCard).toContainText('Total TTC')
    await expect(totauxCard.locator('.sum__total.num')).toContainText(/\d[\d\s\u202f,.]*\s*€/)

    // Avant validation, le bouton d'accès au document PDF est désactivé
    await expect(page.getByRole('button', { name: /Voir le devis \/ PDF/i })).toBeDisabled()

    // 2. Coche les 3 contrôles obligatoires et valide le devis
    const guardSection = page.locator('section.guard')
    await guardSection.getByLabel('Prix et quantités vérifiés').check()
    await guardSection.getByLabel('Taux de TVA et règles RGE vérifiés').check()
    await guardSection.getByLabel('Attestation TVA réduite à demander au client').check()

    const validateBtn = guardSection.getByRole('button', { name: /Valider et enregistrer le devis/i })
    await expect(validateBtn).toBeEnabled()
    await validateBtn.click()

    // 3. Confirmation de validation par Bruno
    await expect(guardSection.getByRole('heading', { name: /Devis D\d{4}-\d+ validé par Bruno/i })).toBeVisible({
      timeout: 15_000,
    })

    // 4. Ouverture du document devis imprimable (/devis/:numero)
    const pdfLink = page.getByRole('link', { name: /Voir le devis \/ PDF/i })
    await expect(pdfLink).toBeVisible()
    await pdfLink.click()

    await expect(page).toHaveURL(/\/devis\/D\d{4}-\d+/)
    await expect(page.getByRole('heading', { level: 1, name: /DEVIS N° D\d{4}-\d+/i })).toBeVisible({ timeout: 15_000 })
    await expect(page.locator('.doc')).toContainText('M. et Mme Gaudin')
    await expect(page.locator('.doc')).toContainText('RGE')
    await expect(page.locator('.doc')).toContainText('TOTAL TTC')
    await expect(page.locator('.doc')).toContainText('Validé par le chiffreur')

    // Vérification du déclenchement impression / PDF sans bloquer le navigateur headless
    await page.evaluate(() => {
      ;(window as unknown as { __printCalled?: boolean }).__printCalled = false
      window.print = () => {
        ;(window as unknown as { __printCalled?: boolean }).__printCalled = true
      }
    })
    const printBtn = page.getByRole('button', { name: /Imprimer \/ PDF/i })
    await expect(printBtn).toBeEnabled()
    await printBtn.click()

    const printCalled = await page.evaluate(() => (window as unknown as { __printCalled?: boolean }).__printCalled)
    expect(printCalled).toBe(true)
  })

  test.fixme('Parcours 2 : Garde-fou Human-in-the-Loop (UI + blocage API HTTP 409)', async ({ page, request }) => {
    // --- Partie 1 : Garde-fou côté interface ---
    await page.goto('/pre-devis/note-01')
    await expect(page.locator('.row-pose')).toBeVisible({ timeout: 15_000 })

    const guardSection = page.locator('section.guard')
    const cbPrix = guardSection.getByLabel('Prix et quantités vérifiés')
    const cbTva = guardSection.getByLabel('Taux de TVA et règles RGE vérifiés')
    const cbAttest = guardSection.getByLabel('Attestation TVA réduite à demander au client')
    const validateBtn = guardSection.getByRole('button', { name: /Valider et enregistrer le devis/i })

    // 0/3 cochées -> désactivé
    await expect(validateBtn).toBeDisabled()

    // 1/3 cochée -> toujours désactivé
    await cbPrix.check()
    await expect(validateBtn).toBeDisabled()

    // 2/3 cochées -> toujours désactivé
    await cbTva.check()
    await expect(validateBtn).toBeDisabled()

    // 3/3 cochées -> activé
    await cbAttest.check()
    await expect(validateBtn).toBeEnabled()

    // Décocher une case -> redevient désactivé
    await cbTva.uncheck()
    await expect(validateBtn).toBeDisabled()

    // --- Partie 2 : Garde-fou côté API (HTTP 409 sur envoi non validé) ---
    const createRes = await request.post('/api/devis', {
      data: {
        client: 'Client Test Garde-Fou E2E',
        ville: 'Angers',
        objet: 'Vérification blocage 409 avant validation Bruno',
        pre_devis: BASE_PRE_DEVIS_PAYLOAD,
      },
    })
    expect(createRes.status()).toBe(201)
    const created = (await createRes.json()) as { numero: string; valide_par_bruno: boolean; statut: string }
    expect(created.numero).toMatch(/^D\d{4}-\d+$/)
    expect(created.valide_par_bruno).toBe(false)
    expect(created.statut).toBe('brouillon')

    // Tentative de passage au statut "envoye" sans validation Bruno -> HTTP 409 obligatoire
    const blockedRes = await request.patch(`/api/devis/${encodeURIComponent(created.numero)}/statut`, {
      data: { statut: 'envoye' },
    })
    expect(blockedRes.status()).toBe(409)
    const blockedBody = (await blockedRes.json()) as { detail?: string }
    expect(blockedBody.detail ?? '').toMatch(/non validé|garde-fou/i)

    // Après validation explicite par Bruno, le changement de statut vers "envoye" est autorisé
    const validateRes = await request.post(`/api/devis/${encodeURIComponent(created.numero)}/valider`)
    expect(validateRes.status()).toBe(200)
    const validated = (await validateRes.json()) as { valide_par_bruno: boolean }
    expect(validated.valide_par_bruno).toBe(true)

    const sendRes = await request.patch(`/api/devis/${encodeURIComponent(created.numero)}/statut`, {
      data: { statut: 'envoye' },
    })
    expect(sendRes.status()).toBe(200)
    const sent = (await sendRes.json()) as { statut: string }
    expect(sent.statut).toBe('envoye')
  })

  test('Parcours 3 : Alertes CRM & Expiration accords fournisseurs', async ({ page }) => {
    // 1. Page /alertes : brief du matin + alerte critique Millet expiré + attestations TVA
    await page.goto('/alertes')
    await expect(page.getByRole('heading', { name: /Ce qui mérite votre attention/i })).toBeVisible()
    await expect(page.locator('.alert-card').first()).toBeVisible({ timeout: 15_000 })

    // Vérifie l'alerte critique sur l'accord expiré Millet
    const milletAlert = page.locator('article.alert-card', { hasText: /Millet/i }).first()
    await expect(milletAlert).toBeVisible()
    await expect(milletAlert).toContainText(/expir/i)
    await expect(milletAlert).toContainText(/Critique/i)

    // Vérifie les alertes d'attestation TVA manquante
    const tvaAlert = page.locator('article.alert-card', { hasText: /attestation/i }).first()
    await expect(tvaAlert).toBeVisible()
    await expect(tvaAlert).toContainText(/TVA/i)

    // Filtrage par sévérité Critique
    await page.getByRole('tab', { name: /Critique/i }).click()
    await expect(milletAlert).toBeVisible()

    // 2. Page /partenariats : tableau des accords fournisseurs avec Millet Expiré
    await page.goto('/partenariats')
    await expect(page.getByRole('heading', { name: /Fournisseurs, accords et catalogue/i })).toBeVisible()

    const milletRow = page.locator('tbody tr', { hasText: /Millet/i }).first()
    await expect(milletRow).toBeVisible({ timeout: 15_000 })
    await expect(milletRow).toContainText(/Expiré/i)

    // Vérifie également le chargement du catalogue produits
    await expect(page.getByRole('heading', { name: /Catalogue produits/i })).toBeVisible()
    await expect(page.getByText('KL-BAIE-ALU-02')).toBeVisible()
  })

  test.fixme('Parcours 4 : Comptabilité — Import CSV latin-1 & Factures fournisseurs', async ({ page }) => {
    const pageErrors: string[] = []
    page.on('pageerror', (err) => pageErrors.push(err.message))

    await page.goto('/comptabilite')
    await expect(page.getByRole('heading', { name: /Entrées et sorties d'argent/i })).toBeVisible()

    // 1. Vérification des KPIs financiers et du graphique de flux mensuels
    await expect(page.getByText(/Facturé clients/i).first()).toBeVisible()
    await expect(page.getByText(/Encaissé/i).first()).toBeVisible()
    await expect(page.getByText(/Achats fournisseurs/i).first()).toBeVisible()
    await expect(page.getByRole('heading', { name: /Flux mensuels/i })).toBeVisible()
    await expect(page.locator('.chart svg[role="img"]')).toBeVisible()

    // 2. Bascule sur la vue Tableau des flux mensuels
    await page.getByRole('tab', { name: /Tableau/i }).click()
    const fluxTable = page.locator('table.table').first()
    await expect(fluxTable).toBeVisible()
    await expect(fluxTable).toContainText('Mois')
    await expect(fluxTable).toContainText(/Solde/i)

    // 3. Vérification du tableau des factures fournisseurs scannées
    await expect(page.getByRole('heading', { name: /Factures fournisseurs scannées/i })).toBeVisible()
    await expect(page.locator('table.table').last().locator('tbody tr').first()).toBeVisible()

    // 4. Test d'import d'un export comptable encodé en latin-1 (ISO-8859-1)
    const csvLatin1 = [
      '# DONNÉES FICTIVES · test E2E latin-1',
      'JournalCode;EcritureDate;CompteNum;CompteLib;PieceRef;EcritureLib;Debit;Credit',
      'VE;20261110;706000;Prestations de services;F2026-901;Fact M. Gaudin rénovation;;4250,50',
      'BQ;20261115;512000;Banque;REL99;VIR CLIENT GAUDIN;4250,50;',
      'AC;20261112;607000;Achats marchandises;FA9901;K-LINE fenêtre été;1890,00;',
    ].join('\n')

    const csvFilePayload = {
      name: 'export_compta_e2e_latin1.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(csvLatin1, 'latin1'),
    }

    const fileInput = page.locator('input[type="file"][accept*="csv"], input[type="file"]').first()
    if ((await fileInput.count()) > 0) {
      await fileInput.setInputFiles(csvFilePayload)
      // Laisse le temps à un éventuel POST /api/comptabilite/import-csv de se terminer
      await page.waitForLoadState('networkidle')
    } else {
      const importBtn = page.getByRole('button', { name: /Importer l'export CSV/i })
      await expect(importBtn).toBeVisible()
      const chooserPromise = page.waitForEvent('filechooser', { timeout: 2_000 }).catch(() => null)
      await importBtn.click()
      const chooser = await chooserPromise
      if (chooser) {
        await chooser.setFiles(csvFilePayload)
        await page.waitForLoadState('networkidle')
      }
    }

    // 5. Le tableau de bord financier reste affiché proprement et sans erreur JS
    await expect(page.getByRole('heading', { name: /Flux mensuels/i })).toBeVisible()
    await expect(page.getByRole('heading', { name: /Factures fournisseurs scannées/i })).toBeVisible()
    await expect(page.locator('.alert--danger')).toHaveCount(0)
    expect(pageErrors).toEqual([])
  })
})
