// Formats d'affichage (issue #13). Lancer : npm test
import { describe, expect, it } from 'vitest'
import { AUJOURDHUI } from '../data/demo'
import { formatDate, formatEur, formatEurRond, formatNombre, formatPct, formatTva, joursAvant } from './format'

// Intl met des espaces insécables : on les normalise pour comparer.
const txt = (s: string) => s.replace(/[  ]/g, ' ')

describe('format', () => {
  it('formate les euros à la française', () => {
    expect(txt(formatEur(1754.63))).toBe('1 754,63 €')
    expect(txt(formatEurRond(1754.63))).toBe('1 755 €')
  })

  it('formate nombres, pourcentages et TVA', () => {
    expect(txt(formatNombre(5.175))).toBe('5,18')
    expect(formatPct(15)).toBe('15 %')
    expect(formatTva(5.5)).toBe('5,5 %')
  })

  it('formate une date ISO en jj/mm/aaaa', () => {
    expect(formatDate('2026-12-31')).toBe('31/12/2026')
  })

  it('compte les jours depuis la date de démo', () => {
    expect(joursAvant(AUJOURDHUI)).toBe(0)
    const d = new Date(AUJOURDHUI)
    d.setDate(d.getDate() + 7)
    expect(joursAvant(d.toISOString().slice(0, 10))).toBe(7)
  })
})
