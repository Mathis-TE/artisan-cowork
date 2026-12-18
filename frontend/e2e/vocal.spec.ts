import { expect, test } from '@playwright/test'

test("l'import d'un mémo vocal est accessible au clavier", async ({ page }) => {
  await page.goto('/pre-devis/vocal')
  const importer = page.getByRole('button', { name: 'Importer un fichier' })
  await importer.focus()
  await expect(importer).toBeFocused()
  const [choix] = await Promise.all([
    page.waitForEvent('filechooser'),
    importer.press('Enter'),
  ])
  expect(await choix.element().getAttribute('type')).toBe('file')
})
