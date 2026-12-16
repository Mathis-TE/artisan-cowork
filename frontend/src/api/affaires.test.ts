import { describe, expect, it } from 'vitest'
import { PHASES, libelleContexte } from './affaires'

describe('phases du pipeline', () => {
  it('suivent exactement les phases de la conception, dans l’ordre', () => {
    expect(PHASES.map((p) => p.code)).toEqual(['contact', 'visite', 'devis_a_faire', 'devis_envoye', 'signe', 'perdu'])
    expect(PHASES.map((p) => p.label)).toEqual([
      'Premier contact',
      'Visite',
      'Devis à faire',
      'Devis envoyé',
      'Signé',
      'Perdu',
    ])
  })
})

describe('contexte du chantier', () => {
  it('affiche « à préciser » pour une valeur inconnue', () => {
    expect(libelleContexte(null)).toBe('à préciser')
    expect(libelleContexte(true)).toBe('oui')
    expect(libelleContexte(false)).toBe('non')
    expect(libelleContexte(3)).toBe('3')
  })
})
