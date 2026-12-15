// Données de démonstration pour ce que l'API ne fournit pas encore
// (suivi des devis, notes, comptabilité, factures, alertes CRM et planning).
//
// Elles sont GÉNÉRÉES depuis les fichiers bruts de /data par
// scripts/generer_donnees_demo.py : rien n'est saisi à la main ici.
// Pour les régénérer :  python scripts/generer_donnees_demo.py
// Les règles d'interprétation appliquées sont dans `regles`.

import brut from './demo.json'
import type { Alerte, Devis, FactureFournisseur, MoisCompta, NoteChantier, StatutDevis } from './types'

/** Date de référence de la démo (« aujourd'hui » pour Bruno). */
export const AUJOURDHUI: string = brut.aujourdhui

export const regles: string[] = brut.regles
export const genereLe: string = brut.genereLe

export const devis = brut.devis as Devis[]
export const pipeline = brut.pipeline as { statut: StatutDevis; nombre: number; montantHt: number }[]
export const kpi = brut.kpi
export const notes = brut.notes as NoteChantier[]
export const compta = brut.compta as MoisCompta[]
export const factures = brut.factures as FactureFournisseur[]
export const planning = brut.planning
export const alertes = brut.alertes as Alerte[]
