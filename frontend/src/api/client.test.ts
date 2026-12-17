// Client de l'API : conversion des réponses FastAPI vers les types du front (issues #12 et #13).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './client'

function repondre(status: number, corps: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(corps), { status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => vi.unstubAllGlobals())

describe('api', () => {
  it('convertit les Decimal envoyés en texte par Pydantic', async () => {
    repondre(200, [{
      ref: 'KL-BAIE-ALU-02', categorie: 'Baies Vitrées', fournisseur: 'K-Line', designation: 'Baie',
      dimensions: '240x215', prix_achat_ht: '980.00', coef_marge: '1.50', temps_pose_h: '4.5',
      taux_horaire_pose: '55', uw: null, source: 'Référentiel',
    }])
    const [p] = await api.produits()
    expect(p.prixAchatHt).toBe(980)
    expect(p.coefMarge).toBe(1.5)
    expect(p.uw).toBeNull()
  })

  it('appelle le pré-devis en POST sur /api', async () => {
    const fetchMock = repondre(200, {
      lignes: [], fourniture_ht: '0', pose_ht: '0', heures: '0', total_ht: '1754.63',
      tva: [{ taux: '5.5', base: '1754.63', montant: '96.50' }], total_ttc: '1851.13',
      mentions_obligatoires: ['m'], alertes: [],
    })
    const r = await api.calculerPreDevis({ lignes: [{ ref_produit: 'KL-BAIE-ALU-02', quantite: 1 }] })
    expect(r.totalHt).toBe(1754.63)
    expect(r.tva[0]).toEqual({ taux: 5.5, base: 1754.63, montant: 96.5 })
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toMatch(/^\/api\/pre-devis\/calculer/)
    expect(init.method).toBe('POST')
  })

  it("remonte le message d'erreur de l'API (ex. envoi sans validation)", async () => {
    repondre(409, { detail: 'Devis non validé par Bruno' })
    await expect(api.devis()).rejects.toEqual(new ApiError(409, 'Devis non validé par Bruno'))
  })

  it('rend lisible un refus de validation (422 de FastAPI)', async () => {
    repondre(422, { detail: [{ loc: ['body', 'categorie'], msg: 'Value error, Catégorie inconnue : Pergolas' }] })
    await expect(api.devis()).rejects.toEqual(new ApiError(422, 'Catégorie inconnue : Pergolas'))
  })
})
