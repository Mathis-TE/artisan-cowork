import { afterEach, describe, expect, it, vi } from 'vitest'
import { EVENEMENT_SESSION_EXPIREE, evenementsSession, signalerSiNonConnecte } from './auth'

describe('client signale une session expirée', () => {
  const ecoute = vi.fn()
  afterEach(() => {
    evenementsSession.removeEventListener(EVENEMENT_SESSION_EXPIREE, ecoute)
    ecoute.mockReset()
  })

  it('un 401 sur une route métier ramène à la connexion', () => {
    evenementsSession.addEventListener(EVENEMENT_SESSION_EXPIREE, ecoute)
    signalerSiNonConnecte(401, '/produits')
    expect(ecoute).toHaveBeenCalledOnce()
  })

  it("ni un mot de passe faux (route /auth/), ni une autre erreur", () => {
    evenementsSession.addEventListener(EVENEMENT_SESSION_EXPIREE, ecoute)
    signalerSiNonConnecte(401, '/auth/connexion')
    signalerSiNonConnecte(500, '/produits')
    expect(ecoute).not.toHaveBeenCalled()
  })
})
