import { describe, expect, it } from 'vitest'
import {
  AUCUNE_MODIFICATION,
  PHASES,
  appliquerModifications,
  estSansModification,
  filtrerAffaires,
  libelleContexte,
  modificationsDepuisSaisie,
  saisieDepuisLignes,
  totalSigne,
  verifierSaisie,
  type Affaire,
  type Extraction,
  type LigneChiffree,
  type LigneExtraite,
  type LigneSaisie,
  type Modifications,
} from './affaires'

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

  it('ne totalise que les devis signés, jamais les budgets évoqués dans les notes', () => {
    const signees = [
      { ...liste[0], phase: 'signe', devis_statut: 'signe', devis_total_ht: '8450.00' },
      { ...liste[1], phase: 'signe', devis_statut: 'signe', devis_total_ht: '1550.50' },
      { ...liste[2], phase: 'signe', devis_total_ht: null }, // signée sans devis : prix inconnu
    ] as unknown as Affaire[]
    expect(totalSigne([...liste, ...signees])).toBe(10000.5)
    expect(totalSigne(liste)).toBe(0)
  })
})

// ---------- Modifications de Bruno à la revue ----------
const extraite = (ref: string, quantite = 1): LigneExtraite => ({ ref, quantite, justification: `${quantite} ${ref}`, doute: null })

const chiffree = (ref: string, quantite = 1): LigneChiffree => ({
  ref_produit: ref, designation: ref, quantite, pu_vente_ht: '400.00', total_fourniture_ht: '400.00', heures_pose: '2',
  total_pose_ht: '110.00', taux_tva: '5.5', code_regle_tva: 'TVA', explication_tva: '', majorations: [], source_catalogue: '',
  pu_catalogue_ht: '400.00', temps_pose_unitaire_h: '2', temps_pose_catalogue_h: '2',
})

const ext = (...lignes: LigneExtraite[]): Extraction => ({ lignes, a_chiffrer_plus_tard: [], questions: [], methode: 'llm' })

describe('modifications de Bruno', () => {
  it('une nouvelle extraction du copilote garde les modifications, les retraits et les ajouts', () => {
    const m: Modifications = {
      lignes: { 'FEN-1': { quantite: 3, pu_vente_ht: 350 }, 'VR-2': { manuelle: true, quantite: 2 } },
      retirees: ['PE-3'],
    }
    const e = appliquerModifications(ext(extraite('FEN-1', 4), extraite('PE-3')), m)
    expect(e.lignes.map((l) => [l.ref, l.quantite, l.pu_vente_ht ?? null, !!l.manuelle])).toEqual([
      ['FEN-1', 3, 350, false],
      ['VR-2', 2, null, true],
    ])
  })

  it('un ajout que le copilote propose ensuite ne fait pas de doublon', () => {
    const e = appliquerModifications(ext(extraite('VR-2', 1)), { lignes: { 'VR-2': { manuelle: true, quantite: 2 } }, retirees: [] })
    expect(e.lignes).toHaveLength(1)
    expect(e.lignes[0]).toMatchObject({ ref: 'VR-2', quantite: 2, manuelle: true })
  })

  it('déduit les modifications de la saisie ; un prix égal au catalogue redevient « catalogue »', () => {
    const lignes = [chiffree('FEN-1', 4), chiffree('PE-3')]
    const saisie = saisieDepuisLignes(lignes)
    saisie[0] = { ...saisie[0], quantite: '2', pu: '380,50' }
    const ajout: LigneSaisie = { ref: 'VR-2', designation: 'Volet', quantite: '1', pu: '', temps: '', manuelle: true }
    const { modifications, changees } = modificationsDepuisSaisie(AUCUNE_MODIFICATION, lignes, [saisie[0], ajout])
    expect(modifications.retirees).toEqual(['PE-3'])
    expect(modifications.lignes['FEN-1']).toEqual({ quantite: 2, pu_vente_ht: 380.5 })
    expect(modifications.lignes['VR-2']).toEqual({ manuelle: true, quantite: 1, pu_vente_ht: null, temps_pose_h: null })
    expect(changees).toEqual(['FEN-1', 'VR-2'])

    const retour = saisieDepuisLignes([{ ...chiffree('FEN-1', 2), pu_vente_ht: '380.50' }])
    retour[0].pu = '400'
    const r = modificationsDepuisSaisie(modifications, [{ ...chiffree('FEN-1', 2), pu_vente_ht: '380.50' }], retour)
    expect(r.modifications.lignes['FEN-1'].pu_vente_ht).toBeNull()
  })

  it('refuse une saisie invalide', () => {
    const l = saisieDepuisLignes([chiffree('FEN-1')])[0]
    expect(verifierSaisie([])).toMatch(/au moins une ligne/)
    expect(verifierSaisie([{ ...l, quantite: '1,5' }])).toMatch(/quantité/)
    expect(verifierSaisie([{ ...l, pu: '-2' }])).toMatch(/prix/)
    expect(verifierSaisie([{ ...l, pu: '1 250,00' }])).toBeNull()
    expect(estSansModification(AUCUNE_MODIFICATION)).toBe(true)
  })
})
