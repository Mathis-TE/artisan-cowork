import { describe, expect, it } from 'vitest'
import { depuisPose, poseVide, versPoseIn } from './planning'

describe('versPoseIn', () => {
  it('heures à la virgule ; heures réelles vides = pose pas encore faite', () => {
    const p = versPoseIn({ ...poseVide, ouvrage: ' Volet roulant ', heuresPrevues: '4,5', heuresReelles: '' })
    expect(p).toMatchObject({ ouvrage: 'Volet roulant', heures_prevues: 4.5, heures_reelles: null })
  })
  it("garde le lien avec l'affaire en modification", () => {
    const pose = {
      id: 7, affaire_id: 3, semaine: '', jour: '', equipe: '', client_nom: 'Mme Pose', adresse: 'Angers',
      ouvrage: 'Fenêtre', heures_prevues: 9.2, heures_reelles: null, ecart_heures: null, note_incident: '',
    }
    expect(versPoseIn(depuisPose(pose))).toMatchObject({ affaire_id: 3, heures_prevues: 9.2, client_nom: 'Mme Pose' })
  })
})
