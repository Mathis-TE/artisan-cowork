import { describe, expect, it } from 'vitest'
import { formulaireVide, versProduitIn } from './referentiel'

describe('versProduitIn', () => {
  it('accepte les décimales à la virgule et met la référence en majuscules', () => {
    const p = versProduitIn({
      ...formulaireVide,
      ref: ' pvc-fen-test-99 ',
      fournisseur: 'Deceuninck',
      categorie: 'Fenêtres PVC',
      designation: 'Fenêtre test',
      prixAchatHt: '312,50',
      coefMarge: '1,5',
      tempsPoseH: '3',
      tauxHorairePose: '55',
      uw: '1,1',
    })
    expect(p).toMatchObject({ ref: 'PVC-FEN-TEST-99', prix_achat_ht: 312.5, coef_marge: 1.5, uw: 1.1 })
  })
  it('Uw vide : pas de performance thermique', () => {
    expect(versProduitIn({ ...formulaireVide, uw: '' }).uw).toBeNull()
  })
})
