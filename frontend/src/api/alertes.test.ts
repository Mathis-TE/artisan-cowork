import { describe, expect, it } from 'vitest'
import { lienAlerte } from './alertes'

describe('lienAlerte', () => {
  it('ouvre le devis concerné', () => {
    expect(lienAlerte('devis-sans-reponse-D2026-101', 'Devis')).toBe('/devis/D2026-101')
    expect(lienAlerte('attestation-D2026-099', 'Devis')).toBe('/devis/D2026-099')
  })
  it('ouvre la liste des devis pour une alerte regroupée', () => {
    expect(lienAlerte('devis-sans-reponse', 'Devis')).toBe('/pre-devis')
  })
  it('ouvre la page du module', () => {
    expect(lienAlerte('facture-avoir-FA5369', 'Factures')).toBe('/factures')
    expect(lienAlerte('planning-Fenêtre bois 2 vantaux', 'Planning')).toBe('/planning')
    expect(lienAlerte('accord-3', 'Partenariats')).toBe('/partenariats')
  })
})
