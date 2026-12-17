import { describe, expect, it } from 'vitest'
import { contexteDevis } from './CopiloteDevis'
import type { Brouillon } from '../api/affaires'

const ligne = (ref: string, code = 'TVA-RENO-01') => ({
  ref_produit: ref, designation: `Produit ${ref}`, quantite: 2, pu_vente_ht: '100.00', total_fourniture_ht: '200.00',
  heures_pose: '2', total_pose_ht: '110.00', taux_tva: '10', code_regle_tva: code, explication_tva: '', majorations: ['MAJ-CHNT-ACCES-08'],
  source_catalogue: 'Tarif',
})

const brouillon = (over: Partial<Brouillon> = {}): Brouillon => ({
  extraction: { lignes: [], a_chiffrer_plus_tard: [], questions: [], methode: 'llm' },
  contexte: { logement_plus_2ans: true, local_pro: false, etage: 3, sans_ascenseur: true, acces_difficile: null, zone_abf: null, depose_integrale: null, annee_construction: null },
  justifications: {},
  questions_contexte: [],
  points_a_verifier: ['Fenêtre cintrée : demander K-Pro'],
  a_chiffrer_plus_tard: [],
  pre_devis_in: null,
  chiffrage: { lignes: [ligne('PVC-FEN-CONF-04'), ligne('KL-BAIE-ALU-02')], fourniture_ht: '400', pose_ht: '220', total_ht: '620', tva: [], total_ttc: '682', mentions_obligatoires: [], alertes: [] },
  tva_bloquee: false,
  alertes: [],
  sources: [],
  ...over,
})

describe('résumé du devis envoyé au copilote', () => {
  it('liste chaque référence avec sa quantité et sa règle de TVA', () => {
    const t = contexteDevis(brouillon())
    expect(t.startsWith('Devis en cours de revue : ')).toBe(true)
    expect(t).toContain('PVC-FEN-CONF-04 x2 (TVA-RENO-01')
    expect(t).toContain('KL-BAIE-ALU-02')
    expect(t).toContain('Étage : 3')
    expect(t).toContain('Fenêtre cintrée')
  })

  it('donne le code de contexte attendu par l’outil de TVA du graphe', () => {
    expect(contexteDevis(brouillon())).toContain('contexte = logement_plus_2_ans')
    const pro = brouillon()
    expect(contexteDevis({ ...pro, contexte: { ...pro.contexte, local_pro: true } })).toContain('contexte = local_professionnel')
    expect(contexteDevis({ ...pro, contexte: { ...pro.contexte, logement_plus_2ans: false } })).toContain('contexte = logement_moins_2_ans')
  })

  it('signale une TVA à confirmer', () => {
    expect(contexteDevis(brouillon({ tva_bloquee: true }))).toContain('À CONFIRMER')
  })

  it('tient dans 4 000 caractères', () => {
    const lignes = Array.from({ length: 200 }, (_, i) => ligne(`REF-${i}-AVEC-UN-NOM-ASSEZ-LONG`))
    const b = brouillon()
    expect(contexteDevis({ ...b, chiffrage: { ...b.chiffrage!, lignes } }).length).toBeLessThanOrEqual(4000)
  })
})
