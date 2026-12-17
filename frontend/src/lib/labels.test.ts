// Libellés des statuts (issues #11 et #13).
import { describe, expect, it } from 'vitest'
import { severite, statutDevis } from './labels'

describe('labels', () => {
  it('a un libellé pour chaque statut de devis renvoyé par l’API', () => {
    for (const s of ['brouillon', 'envoye', 'en_attente', 'relance', 'signe', 'refuse'] as const)
      expect(statutDevis[s], s).toBeDefined()
  })

  it('affiche les alertes critiques en rouge', () => {
    expect(severite.critique.tone).toBe('danger')
  })
})
