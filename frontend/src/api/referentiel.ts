// Catalogue modifiable par Bruno : la base fait foi, l'API recopie chaque changement dans le graphe du copilote.
import type { Produit } from '../data/types'
import { requete } from './client'

export interface ProduitIn {
  ref: string
  fournisseur: string
  categorie: string
  designation: string
  dimensions: string
  prix_achat_ht: number
  coef_marge: number
  temps_pose_h: number
  taux_horaire_pose: number
  uw: number | null
  source: string
}

/** Valeurs saisies, en texte : les nombres acceptent la virgule. */
export interface FormulaireProduit {
  ref: string
  fournisseur: string
  categorie: string
  designation: string
  dimensions: string
  prixAchatHt: string
  coefMarge: string
  tempsPoseH: string
  tauxHorairePose: string
  uw: string
  source: string
}

export const formulaireVide: FormulaireProduit = {
  ref: '',
  fournisseur: '',
  categorie: '',
  designation: '',
  dimensions: '',
  prixAchatHt: '',
  coefMarge: '',
  tempsPoseH: '',
  tauxHorairePose: '',
  uw: '',
  source: '',
}

const nombre = (s: string) => Number(s.trim().replace(/\s/g, '').replace(',', '.'))

export function versProduitIn(f: FormulaireProduit): ProduitIn {
  return {
    ref: f.ref.trim().toUpperCase(),
    fournisseur: f.fournisseur,
    categorie: f.categorie,
    designation: f.designation.trim(),
    dimensions: f.dimensions.trim(),
    prix_achat_ht: nombre(f.prixAchatHt),
    coef_marge: nombre(f.coefMarge),
    temps_pose_h: nombre(f.tempsPoseH),
    taux_horaire_pose: nombre(f.tauxHorairePose),
    uw: f.uw.trim() ? nombre(f.uw) : null,
    source: f.source.trim(),
  }
}

const texte = (n: number | null) => (n === null ? '' : String(n).replace('.', ','))

export function depuisProduit(p: Produit): FormulaireProduit {
  return {
    ref: p.ref,
    fournisseur: p.fournisseur,
    categorie: p.categorie,
    designation: p.designation,
    dimensions: p.dimensions,
    prixAchatHt: texte(p.prixAchatHt),
    coefMarge: texte(p.coefMarge),
    tempsPoseH: texte(p.tempsPoseH),
    tauxHorairePose: texte(p.tauxHorairePose),
    uw: texte(p.uw),
    source: p.source,
  }
}

export interface ChoixReferentiel {
  categories: string[]
  fournisseurs: string[]
}

export const catalogue = {
  choix: () => requete<ChoixReferentiel>('/referentiel/choix'),
  ajouter: (p: ProduitIn) => requete<unknown>('/produits', { method: 'POST', body: JSON.stringify(p) }),
  modifier: (p: ProduitIn) => {
    const { ref, ...corps } = p
    return requete<unknown>(`/produits/${encodeURIComponent(ref)}`, { method: 'PUT', body: JSON.stringify(corps) })
  },
  modifierAccord: (id: number, a: { accord_actif: boolean; remise_pct: number; date_fin: string | null; note: string }) =>
    requete<unknown>(`/accords/${id}`, { method: 'PUT', body: JSON.stringify(a) }),
  supprimer: (ref: string) => requete<void>(`/produits/${encodeURIComponent(ref)}`, { method: 'DELETE' }),
}
