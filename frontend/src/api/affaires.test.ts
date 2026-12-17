import { describe, expect, it } from 'vitest'
import { PHASES, filtrerAffaires, libelleContexte, totalBudget, type Affaire } from './affaires'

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

describe('filtre et totaux du pipeline', () => {
  const base = { client_id: 1, type_client: 'particulier', phase: 'visite', nb_notes: 0, devis_numero: null, devis_statut: null }
  const liste = [
    { ...base, id: 1, client_nom: 'Pasquier', titre: 'Fenêtres PVC', ville: 'Vannes', budget_ht: 12000 },
    { ...base, id: 2, client_nom: 'Rouxel', titre: "Porte d'entrée alu", ville: 'Auray', budget_ht: null },
    { ...base, id: 3, client_nom: 'Millet', titre: 'Volets', ville: null, budget_ht: 3500 },
  ] as unknown as Affaire[]

  it('cherche sans tenir compte des accents ni de la casse, sur client, objet et ville', () => {
    expect(filtrerAffaires(liste, 'fenetres').map((a) => a.id)).toEqual([1])
    expect(filtrerAffaires(liste, 'AURAY').map((a) => a.id)).toEqual([2])
    expect(filtrerAffaires(liste, '  ').map((a) => a.id)).toEqual([1, 2, 3])
  })

  it('additionne les budgets connus', () => {
    expect(totalBudget(liste)).toBe(15500)
    expect(totalBudget([])).toBe(0)
  })
})
