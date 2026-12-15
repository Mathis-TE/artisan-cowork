// Calcul de démonstration pour la maquette du pré-devis.
// En production, TOUS les calculs sont faits par le moteur déterministe
// du back-end (CDCF §5.1 « zéro hallucination sur les prix ») :
// ce module ne sert qu'à rendre la maquette interactive.

import type { Produit, TauxTva } from '../data/types'

export interface Majoration {
  code: string
  libelle: string
  pct: number
}

export interface LigneDevis {
  produit: Produit
  quantite: number
  designationNote: string
  majorations: Majoration[]
  tva: TauxTva
  regleTva: string
}

export interface LigneCalculee extends LigneDevis {
  puVenteHt: number
  totalFournitureHt: number
  heuresBase: number
  heuresTotales: number
  totalPoseHt: number
}

const arrondi = (n: number) => Math.round(n * 100) / 100

export function calculerLigne(l: LigneDevis): LigneCalculee {
  const puVenteHt = arrondi(l.produit.prixAchatHt * l.produit.coefMarge)
  const heuresBase = l.produit.tempsPoseH * l.quantite
  const sommeMaj = l.majorations.reduce((s, m) => s + m.pct, 0)
  const heuresTotales = heuresBase * (1 + sommeMaj / 100)
  return {
    ...l,
    puVenteHt,
    totalFournitureHt: arrondi(puVenteHt * l.quantite),
    heuresBase,
    heuresTotales,
    totalPoseHt: arrondi(heuresTotales * l.produit.tauxHorairePose),
  }
}

export function totaux(lignes: LigneCalculee[]) {
  const parTaux = new Map<TauxTva, number>()
  for (const l of lignes) {
    const ht = l.totalFournitureHt + l.totalPoseHt
    parTaux.set(l.tva, arrondi((parTaux.get(l.tva) ?? 0) + ht))
  }
  const totalHt = arrondi([...parTaux.values()].reduce((a, b) => a + b, 0))
  const tva = [...parTaux.entries()].map(([taux, base]) => ({
    taux,
    base,
    montant: arrondi((base * taux) / 100),
  }))
  const totalTva = arrondi(tva.reduce((s, t) => s + t.montant, 0))
  return {
    fournitureHt: arrondi(lignes.reduce((s, l) => s + l.totalFournitureHt, 0)),
    poseHt: arrondi(lignes.reduce((s, l) => s + l.totalPoseHt, 0)),
    heures: lignes.reduce((s, l) => s + l.heuresTotales, 0),
    totalHt,
    tva,
    totalTtc: arrondi(totalHt + totalTva),
  }
}

export const MAJ_DEPOSE: Majoration = { code: 'MAJ-CHNT-DEPOSE-07', libelle: 'Dépose totale ancien dormant bois', pct: 25 }
export const MAJ_ACCES: Majoration = { code: 'MAJ-CHNT-ACCES-08', libelle: 'Accès difficile, manutention à 2', pct: 15 }
export const MAJ_CENTRE: Majoration = { code: 'MAJ-CHNT-CENTRE-09', libelle: 'Hyper-centre / zone ABF', pct: 10 }
