// Libellés des statuts (issues #11 et #13).
import { describe, expect, it } from 'vitest'
import { devis } from '../data/demo'
import { severite, statutDevis } from './labels'

describe('labels', () => {
  it('a un libellé pour chaque statut présent dans les données de Bruno', () => {
    for (const d of devis) expect(statutDevis[d.statut], d.statut).toBeDefined()
  })

  it('affiche les alertes critiques en rouge', () => {
    expect(severite.critique.tone).toBe('danger')
  })
})
