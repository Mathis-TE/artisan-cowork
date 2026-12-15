// DONNÉES DE DÉMONSTRATION — issues des fichiers de /data et /sujet,
// normalisées à la main. Uniquement pour ce que l'API ne fournit pas encore :
// historique du suivi des devis, notes de chantier, comptabilité, alertes CRM.
// Produits, accords, alertes fournisseurs et chiffrage viennent de l'API (src/api).

import type {
  Alerte,
  Devis,
  FactureFournisseur,
  MoisCompta,
  NoteChantier,
  StatutDevis,
} from './types'

/** Date de référence de la maquette (« aujourd'hui » pour Bruno). */
export const AUJOURDHUI = '2026-12-15'

export const devis: Devis[] = [
  { numero: 'D2026-006', date: '2026-11-30', client: 'Mme Nguyen', ville: 'Trélazé', objet: 'Baie coulissante alu 240, Fenêtre alu 1 vantail', montantHt: 16980, tva: 5.5, statut: 'relance', relances: 1, attestation: 'a_fournir' },
  { numero: 'D2026-001', date: '2026-11-28', client: 'Mme Pasquier', ville: 'Angers', objet: "Porte d'entrée alu, Fenêtre alu 1 vantail, Volet battant bois", montantHt: 7920, tva: 5.5, statut: 'signe', relances: 0, attestation: 'fournie' },
  { numero: 'D2026-003', date: '2026-11-10', client: 'Mme Bertrand-Lemoine', ville: 'Angers', objet: "Fenêtre bois 2 vantaux, Porte d'entrée alu, Fenêtre PVC 2 vantaux", montantHt: 8330, tva: 10, statut: 'signe', relances: 0, attestation: 'fournie' },
  { numero: 'D2026-099', date: '2026-11-04', client: 'Mme Pasquier', ville: 'Avrillé', objet: 'Fenêtres PVC 2 vantaux ×3', montantHt: 2460, tva: 5.5, statut: 'envoye', relances: 0, attestation: 'non_fournie' },
  { numero: 'D2026-005', date: '2026-10-17', client: 'M. Rouxel', ville: 'Beaucouzé', objet: 'Porte-fenêtre PVC', montantHt: 890, tva: 20, statut: 'en_attente', relances: 2, attestation: 'non_applicable' },
  { numero: 'D2026-002', date: '2026-10-11', client: 'Copro. Résidence du Lac', ville: 'Les Ponts-de-Cé', objet: "Porte d'entrée alu, Volet battant bois", montantHt: 2910, tva: 20, statut: 'envoye', relances: 1, attestation: 'non_applicable' },
  { numero: 'D2026-008', date: '2026-10-06', client: 'Mme Bertrand-Lemoine', ville: 'Beaucouzé', objet: "Porte d'entrée alu", montantHt: 8600, tva: 5.5, statut: 'perdu', relances: 2, attestation: 'non_applicable' },
  { numero: 'D2026-098', date: '2026-09-22', client: 'SCI Les Tilleuls', ville: 'Angers', objet: 'Fenêtres alu 1 vantail ×12', montantHt: 7308, tva: 5.5, statut: 'signe', relances: 0, attestation: 'non_fournie' },
  { numero: 'D2026-004', date: '2026-07-18', client: 'Mme Bertrand-Lemoine', ville: 'Brissac', objet: 'Volet roulant élec., Fenêtre alu 1 vantail, Baie coulissante alu 240', montantHt: 16845, tva: 10, statut: 'relance', relances: 2, attestation: 'fournie' },
  { numero: 'D2026-009', date: '2026-04-16', client: 'SCI Les Tilleuls', ville: 'Beaucouzé', objet: 'Fenêtre PVC 2 vantaux', montantHt: 3060, tva: 5.5, statut: 'signe', relances: 1, attestation: 'fournie' },
  { numero: 'D2026-010', date: '2026-02-17', client: 'Mme Chauvin', ville: 'Brissac', objet: 'Baie coulissante alu 240', montantHt: 4760, tva: 20, statut: 'a_refaire', relances: 1, attestation: 'non_applicable' },
]

/** Répartition du portefeuille complet (≈ 100 devis du suivi 2026 normalisé). */
export const pipeline: { statut: StatutDevis; nombre: number; montantHt: number }[] = [
  { statut: 'brouillon', nombre: 3, montantHt: 14210 },
  { statut: 'a_refaire', nombre: 4, montantHt: 21480 },
  { statut: 'envoye', nombre: 18, montantHt: 112360 },
  { statut: 'en_attente', nombre: 9, montantHt: 48920 },
  { statut: 'relance', nombre: 14, montantHt: 96140 },
  { statut: 'signe', nombre: 38, montantHt: 251870 },
  { statut: 'perdu', nombre: 14, montantHt: 87300 },
]

export const notes: NoteChantier[] = [
  { id: 'note_01', fichier: 'note_01.txt', client: 'M. et Mme Gaudin', date: '2026-10-14', source: 'texte', statut: 'pre_devis', extrait: 'salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok…', manques: [] },
  { id: 'note_02', fichier: 'note_02.txt', client: 'Mme Pasquier', date: '2026-11-02', source: 'texte', statut: 'incomplete', extrait: 'appart 3e étage SANS ascenseur !! 4 fenêtres pvc 2v, dont 1 cintrée…', manques: ['Fenêtre cintrée hors catalogue — prix KPRO requis'] },
  { id: 'note_03', fichier: 'note_03.txt', client: 'SCI Les Tilleuls', date: '2026-11-18', source: 'texte', statut: 'incomplete', extrait: '6 logements, 12 fen alu 1v + 6 PE, local commercial au RDC…', manques: ['Contact syndic inconnu', 'Ventilation TVA 5,5 % / 20 % à confirmer'] },
  { id: 'note_04', fichier: 'note_04.txt', client: 'M. Rouxel', date: '2026-12-12', source: 'vocal', statut: 'a_analyser', extrait: "la porte d'entrée en alu gris comme chez le voisin, et puis les volets battants en bois…", manques: [] },
]

export const factures: FactureFournisseur[] = [
  { numero: 'FA5369', fournisseur: "Menuiz'Ouest", scan: 'scan_DOC_20260452.jpg', date: '2026-04-21', totalHt: 3184.5, statut: 'avoir_attendu', mention: 'voir avoir' },
  { numero: 'FA9615', fournisseur: 'FenêtrAlu SAS', scan: 'scan_Numérisation_20260695.jpg', date: '2026-06-24', totalHt: 4912, statut: 'avoir_attendu', mention: 'voir avoir' },
  { numero: 'FA2051', fournisseur: 'KPRO Menuiseries', scan: 'scan_IMG_20260256.jpg', date: '2026-02-25', totalHt: 2236.8, statut: 'payee', mention: 'payé chq 12/03' },
  { numero: 'FA1874', fournisseur: 'KPRO Menuiseries', scan: 'scan_DOC_20260156.jpg', date: '2026-01-15', totalHt: 1590, statut: 'payee', mention: 'PAYÉ' },
  { numero: 'FA4410', fournisseur: 'FenêtrAlu SAS', scan: 'scan_Numérisation_20260392.jpg', date: '2026-03-30', totalHt: 5478.11, statut: 'en_attente', ecartAccord: 0 },
  { numero: 'FA7702', fournisseur: "Menuiz'Ouest", scan: 'scan_IMG_20260569.jpg', date: '2026-05-18', totalHt: 2744.4, statut: 'en_attente' },
]

/** Totaux mensuels calculés depuis export_compta_2026_cabinet.csv
 *  (VE = facturé clients, BQ = encaissements, AC = achats fournisseurs). */
export const compta: MoisCompta[] = [
  { mois: 'Janv.', facture: 0, encaisse: 6658, achats: 16570 },
  { mois: 'Févr.', facture: 26509, encaisse: 25870, achats: 22002 },
  { mois: 'Mars', facture: 21091, encaisse: 15177, achats: 54470 },
  { mois: 'Avr.', facture: 54789, encaisse: 22445, achats: 22402 },
  { mois: 'Mai', facture: 41207, encaisse: 5018, achats: 41755 },
  { mois: 'Juin', facture: 75321, encaisse: 3434, achats: 54984 },
  { mois: 'Juil.', facture: 56034, encaisse: 8422, achats: 67740 },
  { mois: 'Août', facture: 26641, encaisse: 16849, achats: 24856 },
  { mois: 'Sept.', facture: 40122, encaisse: 9882, achats: 49319 },
  { mois: 'Oct.', facture: 29638, encaisse: 17233, achats: 17153 },
  { mois: 'Nov.', facture: 36846, encaisse: 2518, achats: 18243 },
]

export const alertes: Alerte[] = [
  { id: 'a1', severite: 'critique', module: 'CRM', titre: 'TVA 5,5 % sans attestation', detail: 'D2026-099 (Mme Pasquier, Avrillé) est envoyé à 5,5 % alors que l’attestation de TVA réduite n’a pas été fournie.', source: 'RGE-FEN-01', action: 'Demander l’attestation' },
  { id: 'a2', severite: 'critique', module: 'CRM', titre: 'TVA 5,5 % sans attestation', detail: 'D2026-098 (SCI Les Tilleuls) est signé à 5,5 % sans attestation. Risque de redressement.', source: 'CGI 278-0 bis A', action: 'Régulariser' },
  { id: 'a5', severite: 'moderee', module: 'CRM', titre: 'Doublon potentiel', detail: 'Le n° « D26 » apparaît sur deux lignes du suivi avec des clients différents.', source: 'SUIVI DEVIS 2026', action: 'Fusionner ou renuméroter' },
  { id: 'a6', severite: 'moderee', module: 'Comptabilité', titre: '2 avoirs fournisseurs attendus', detail: 'FA5369 (Menuiz’Ouest) et FA9615 (FenêtrAlu) portent la mention manuscrite « voir avoir ».', source: 'OCR scans', action: 'Relancer les fournisseurs' },
  { id: 'a7', severite: 'moderee', module: 'CRM', titre: '6 devis sans réponse depuis plus de 15 jours', detail: 'Dont D2026-002 (Copro. Résidence du Lac) envoyé le 11/10.', source: 'Seuil N = 15 j', action: 'Relancer' },
  { id: 'a8', severite: 'info', module: 'Planning', titre: 'Dépassement d’heures sur les baies alu', detail: '+22 % d’heures réelles en moyenne sur les 9 dernières poses de baies coulissantes.', source: 'planning poses 2026', action: 'Revoir le temps de pose' },
  { id: 'a9', severite: 'info', module: 'Devis', titre: 'Note vocale à analyser', detail: 'note_04 (M. Rouxel) a été transcrite et attend l’extraction.', source: 'note_04.txt', action: 'Analyser' },
]
