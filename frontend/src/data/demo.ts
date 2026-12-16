// Données de démonstration pour ce que l'API ne fournit pas encore : la date de référence
// de la démo et les alertes CRM. Le reste (devis, notes, comptabilité, factures, planning)
// vient désormais de l'API.
//
// Elles sont GÉNÉRÉES depuis les fichiers bruts de /data par
// scripts/generer_donnees_demo.py : rien n'est saisi à la main ici.
// Pour les régénérer :  python scripts/generer_donnees_demo.py
// Les règles d'interprétation appliquées sont dans `regles`.

import brut from './demo.json'
import type { Alerte } from './types'

/** Date de référence de la démo (« aujourd'hui » pour Bruno). */
export const AUJOURDHUI: string = brut.aujourdhui

export const regles: string[] = brut.regles
export const genereLe: string = brut.genereLe

export const alertes = brut.alertes as Alerte[]
