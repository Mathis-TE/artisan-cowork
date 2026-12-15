# Cahier des Charges Fonctionnel (CDCF) — Copilote « Ateliers Michel »

**Rôles couverts** : Maîtrise d'Ouvrage (MOA) & Maîtrise d'Œuvre (MOE)  
**Client / Bénéficiaire** : Ateliers Michel — Entreprise de menuiserie RGE (Angers)  
**Utilisateur principal** : Bruno (codirigeant, chiffreur), Équipe de pose (Kevin, Théo, intérim), Cabinet comptable  

---

## 1. Contexte, Enjeux et Objectifs (MOA)

### 1.1 Constat initial
Les Ateliers Michel réalisent environ **1 100 devis par an**. Aujourd'hui, Bruno rédige ses devis manuellement le soir, à raison d'environ **75 minutes par devis**, en croisant des sources hétérogènes et non unifiées :
- Des tableurs de suivi et de tarifs personnels contenant des doublons, des formats incohérents et des valeurs approximatives ;
- Un référentiel de produits, de règles RGE/TVA et d'accords fournisseurs ;
- Des notes de chantier textuelles ou vocales transcrites ;
- D'anciens devis PDF aux mises en page variables ;
- Des factures fournisseurs scannées et des exports comptables.

### 1.2 Objectif du projet
Concevoir et déployer une application web accessible par une URL unique (**Copilote des Ateliers Michel**) permettant de centraliser, fiabiliser et automatiser la chaîne métier :
1. **Piloter l'activité commerciale** via un CRM intelligent indiquant l'état d'avancement des devis et le nombre de notes de chantier chargées/traitées ;
2. **Générer des propositions de devis** structurées sur le modèle des anciens devis, à partir des notes de chantier et de règles métier explicites (TVA, RGE, marge de Bruno, partenariats fournisseurs, majorations de pose) ;
3. **Gérer les partenariats fournisseurs** et prévenir Bruno avant ou lors de leur expiration ;
4. **Suivre la comptabilité** (sorties et entrées d'argent) à partir des factures fournisseurs scannées, des devis signés et des exports comptables.

> [!IMPORTANT]
> **Garde-fou métier fondamental (Human-in-the-Loop)** : Aucun prix ni devis généré par le système ne peut être envoyé au client sans **validation humaine explicite** de Bruno. Chaque calcul (TVA, RGE, remise, marge) doit être **traçable** et citer la règle ou la source exacte appliquée.

---

## 2. Inventaire des Sources de Données & Règles d'Ingestion

L'analyse des documents fournis met en évidence 6 sources de données à absorber, nettoyer et relier dans le système :

| Source | Fichier(s) de référence | Format & Particularités constatées | Actions d'ingestion & de normalisation requises |
| :--- | :--- | :--- | :--- |
| **Suivi des devis** | `SUIVI DEVIS 2026 v3 FINAL (2).xlsx` | Feuilles `suivi devis 2026 (vrai)`, `tarifs perso`, `Feuil3`. Numéros hétérogènes (`D2026-001`, `D2`, `2026/7`), dates mixtes (numéros de série Excel `46354`, `11/10`, `17-10-26`), montants avec/sans `€` et espaces, TVA ambiguë (`5,5 RGE`, `?`, vide), statuts non normalisés (`SIGNE`, `signé`, `à refaire`), doublons (`D26`). | Normalisation ISO des dates, typage numérique des montants HT/TTC, standardisation des statuts, détection et fusion/signalement des doublons. |
| **Référentiels métier** | `2-Referentiels-Ateliers-Michel.xlsx` | 3 onglets structurés : `Grille_Tarifs_Fournisseurs` (14 produits), `Regles_RGE_2026` (9 règles), `Accords_Fournisseurs` (5 partenaires). | Chargement comme **source de vérité** dans le graphe de connaissances et la base SQL. |
| **Notes de chantier** | `note_01.txt` à `note_04.txt` | Texte libre avec abréviations (`VR élec`, `2v`, `PE`, `RDC`), incertitudes (`?? demander kpro`, `M. ??? numéro perdu`), ou mémo vocal transcrit (`note_04.txt`). | Extraction d'entités nommées (NER) via LLM avec détection explicite des zones d'ombre à faire valider par Bruno. |
| **Anciens devis** | `devis_Pasquier_3.pdf`, `devis_Pasquier_5.pdf`, `devis_Saint-Sylvain_4.pdf`, `devis_Tilleuls_1.pdf`, `devis_Tilleuls_2.pdf` | PDF avec en-têtes variables (`Ateliers Michel - Menuiserie`, `ATELIERS MICHEL`, `A. MICHEL menuiserie RGE`), lignes `Pose et dépose` parfois absentes (`DV31`), et **anomalies TVA** (`D2026-099` et `D98` à 5,5 % avec `Attestation TVA réduite : NON FOURNIE`). Le nom du fichier ne correspond pas toujours au client interne du PDF. | Extraction du contenu réel (ne jamais se fier au nom de fichier), reprise de la structure type pour la génération, audit rétroactif des anomalies. |
| **Factures fournisseurs** | `scan_DOC_20260156.jpg`, `scan_DOC_20260452.jpg`, `scan_IMG_20260256.jpg`, `scan_IMG_20260569.jpg`, `scan_Numérisation_20260392.jpg`, `scan_Numérisation_20260695.jpg` | Scans inclinés (`KPRO Menuiseries`, `MENUIZ'OUEST`, `FENÊTRALU SAS`), tableaux `Réf \| Désignation \| Qté \| PU HT`, TVA 20 %, et tampons/mentions critiques : `PAYÉ`, `payé chq 12/03`, `voir avoir`. | Redressement + OCR / LLM Vision, rapprochement des lignes avec le catalogue produits et les accords fournisseurs, détection des avoirs. |
| **Planning des poses** | `planning poses 2026.xlsx` | 110 lignes (`semaine`, `jour`, `équipe`, `client`, `adresse`, `ouvrage`, `heures prévues`, `heures réelles`, `note` : `pluie`, `manque joint`, `client absent`, `reprise SAV`). | Suivi de l'exécution post-signature, calcul des écarts heures prévues vs réelles, suivi des reprises SAV. |
| **Export comptable** | *Mentionné dans `LISEZ-MOI.txt`* | CSV du cabinet comptable (séparateur `;`, décimales `,`, encodage `latin-1`). *Note : fichier absent du lot initial, à connecter.* | Connecteur d'import CSV `latin-1` pour le rapprochement des encaissements et décaissements réels. |

---

## 3. Architecture Conceptuelle des Données (Modèle Cible)

Le cœur du système repose sur un couplage **Base Relationnelle (SQL)** + **Graphe de Connaissances** reliant toutes les entités métier :

```mermaid
flowchart LR
    Client["Client (Particulier / SCI / Collectivité)"] --> Chantier["Chantier (Adresse, Année, Accès, Étage)"]
    Note["Note de chantier (Texte / Vocal)"] --> Chantier
    Chantier --> Devis["Devis (Statut, HT, TVA, TTC, Attestation)"]
    Devis --> LigneDevis["Ligne d'ouvrage"]
    LigneDevis --> Produit["Produit (Référentiel / Tarif perso)"]
    LigneDevis --> Regle["Règle RGE / TVA / Majoration"]
    Produit --> Fournisseur["Fournisseur"]
    Fournisseur --> Accord["Accord Partenariat (Remise %, Date fin)"]
    Fournisseur --> FactureFourn["Facture Fournisseur (Scan OCR, Avoir, Statut paiement)"]
    Devis --> Planning["Planning Pose (Équipe, Heures prévues/réelles, SAV)"]
    Devis --> Compta["Flux Comptables (Entrées / Sorties)"]
    FactureFourn --> Compta
```

---

## 4. Spécifications Fonctionnelles Détaillées

### Module 1 : CRM Intelligent & Suivi d'Avancement des Devis

#### 1.1 Objectif
Offrir à Bruno une vue temps réel de son portefeuille commercial, depuis la prise de note sur chantier jusqu'à la signature et la pose, en éliminant les saisies multiples et les oublis.

#### 1.2 Fonctionnalités principales
1. **Tableau de bord de pilotage** :
   - **Compteur de notes de chantier** : nombre total de notes chargées, ventilées par état (`À analyser`, `Pré-devis généré`, `Validé / Transformé en devis`, `Incomplète - action requise`).
   - **Pipeline des devis par statut normalisé** :
     - `Brouillon / Pré-devis` (issu d'une note de chantier)
     - `À refaire`
     - `Envoyé`
     - `En attente` (ex. attente aides MaPrimeRénov)
     - `Relancé` (avec compteur de relances : `1x`, `2x`, etc.)
     - `Signé`
     - `Perdu`
   - **Indicateurs clés (KPI)** : nombre de devis en cours, taux de signature (`Signés / (Signés + Perdus + Envoyés)`), chiffre d'affaires prévisionnel par mois, CA signé vs CA encaissé.
2. **Fiche Client & Chantier unifiée** :
   - Regroupement par client et adresse (ex. `Mme Pasquier` à Angers / Trélazé / Avrillé / Beaucouzé).
   - Historique complet : notes de chantier associées, devis émis, relances effectuées, interventions de pose planifiées et retours SAV.
3. **Détecteur d'anomalies CRM** :
   - Alerte si un devis à **TVA 5,5 %** n'a pas d'attestation TVA réduite fournie (cas `D2026-099` et `D98`).
   - Alerte sur les **doublons potentiels** (même client + même montant/ouvrages ou même n° de devis comme `D26`).
   - Alerte sur les **devis sans réponse** depuis plus de $N$ jours (paramétrable, ex. 15 jours) pour déclencher une relance.
   - Alerte sur les **dépassements d'heures de pose** ou reprises SAV récurrentes sur un type d'ouvrage.

---

### Module 2 : Copilote de Proposition de Devis

#### 2.1 Objectif
Réduire le temps de rédaction d'un devis de **75 minutes à moins de 10 minutes** en transformant automatiquement une note de chantier en proposition chiffrée conforme à la structure des anciens devis et aux règles métier exactes.

#### 2.2 Workflow de génération d'un devis
1. **Chargement d'une note de chantier** (saisie texte, upload `.txt`, ou transcription vocale).
2. **Analyse & Extraction structurée (LLM + NER)** :
   - Identification du **client**, de la **localisation**, du **type de bien** et de son **ancienneté** (ex. `maison 1978` → > 2 ans ; `local commercial au RDC` → local professionnel).
   - Extraction des **ouvrages demandés** : quantité, type (`fenêtre 2v PVC`, `baie 240 alu RAL 7016`, `volet roulant élec Somfy`, `porte d'entrée alu`), dimensions si précisées.
   - Détection des **contraintes chantier** : dépose totale (`remplace ancienne bois`), accès (`3e étage sans ascenseur`, `jardin étroit, prévoir 2 pers`), urgence/délai (`fin janvier`), budget cible (`budget max 6000`), éléments différés (`cuisine on verra plus tard`), informations manquantes (`numéro perdu`, `?? demander kpro`).
3. **Correspondance Produit & Gestion du Hors-Catalogue** :
   - Rapprochement avec les 14 produits de `Grille_Tarifs_Fournisseurs` et les 8 références de `tarifs perso`.
   - Si un ouvrage est hors catalogue standard (ex. `fenêtre cintrée` dans `note_02.txt`), le système le signale explicitement en **alerte bloquante avant chiffrage final** (« Demande de prix fournisseur requise : KPRO / Deceuninck »).
4. **Moteur de calcul exact (Logique Métier)** :
   - **A. Prix d'achat & Accord fournisseur** :
     - Prix catalogue fournisseur : `Prix_Achat_Brut_HT`.
     - Si un **accord fournisseur actif** existe à la date du devis (`Accord_Actif = Oui` et `Date_Devis <= Date_Fin_Accord`), application de la remise négociée :
       $$\text{Prix\_Achat\_Net\_HT} = \text{Prix\_Achat\_Brut\_HT} \times \left(1 - \frac{\text{Remise\_Negociee\_Pct}}{100}\right)$$
     - *Note de conception MOA/MOE* : Paramétrer si la remise fournisseur vient augmenter la marge de Bruno (prix de vente calculé sur le prix brut) ou réduire le prix client. Par défaut, le prix de vente catalogue reste basé sur le prix d'achat brut multiplié par le coefficient de marge, la remise négociée constituant une marge additionnelle pour l'atelier (sauf remise commerciale accordée au client).
   - **B. Application de la Marge de Bruno** :
     - **Règle du Référentiel (`Grille_Tarifs_Fournisseurs`)** : Chaque produit possède un `Coefficient_Marge` dédié (entre `1,40` et `1,65`) donnant `Prix_Vente_Base_HT = Prix_Achat_HT * Coefficient_Marge`.
     - **Règle historique `tarifs perso` de Bruno** : L'analyse des tarifs personnels de Bruno révèle une règle uniforme où `Prix_Achat_HT = Prix_Vente_HT * 0,62`, soit un **coefficient multiplicateur fixe de `1 / 0,62 ≈ 1,6129`** (38 % de marge brute sur le prix de vente).
     - Le module doit permettre à Bruno de choisir par défaut le **coefficient du référentiel** (recommandé pour la cohérence catalogue) tout en affichant en regard le **prix selon sa marge historique (38 %)** et le taux de marge réel résultant, avec possibilité d'ajustement manuel avant validation.
   - **C. Calcul de la Pose, Dépose & Majorations Chantier** :
     - Temps de base : `Temps_Pose_Heures` × `Quantité`.
     - Majorations cumulables issues des notes de chantier (`Regles_RGE_2026`) :
       - `MAJ-CHNT-DEPOSE-07` (**+25 %** temps MO) : dépose totale d'ancien dormant bois/acier scellé.
       - `MAJ-CHNT-ACCES-08` (**+15 %** temps MO) : à partir du 2e étage sans ascenseur ou accès difficile nécessitant manutention manuelle lourde.
       - `MAJ-CHNT-CENTRE-09` (**+10 %** temps MO) : hyper-centre piéton ou zone protégée ABF.
     - Formule :
       $$\text{Heures\_Pose\_Totales} = \text{Heures\_Base} \times \left(1 + \sum \text{Majorations\_Pct}\right)$$
       $$\text{Montant\_Pose\_HT} = \text{Heures\_Pose\_Totales} \times \text{Taux\_Horaire\_Pose\_HT}$$
       *(Avec `Taux_Horaire_Pose_HT` = **55,00 €/h** en pose standard, **60,00 €/h** pour les ouvrages de fabrication interne Atelier Michel).*
   - **D. Arbre de décision TVA & Éligibilité RGE** :
     - **Cas 1 — TVA 20,0 % (`TVA-NEUF-AGENC-06`)** : Logement achevé depuis < 2 ans, local professionnel/commercial (ex. RDC de la SCI Tilleuls), ou agencement mobilier pur (dressing, bibliothèque).
     - **Cas 2 — TVA 5,5 % (Rénovation énergétique RGE)** : Logement achevé depuis > 2 ans **ET** respect des seuils techniques par catégorie :
       - `RGE-FEN-01` (Fenêtres / Portes-fenêtres) : $U_w \le 1,30\text{ W/m}^2\text{K}$ et $S_w \ge 0,3$.
       - `RGE-BAIE-02` (Baies vitrées coulissantes) : $U_w \le 1,40\text{ W/m}^2\text{K}$.
       - `RGE-PORTE-03` (Portes d'entrée sur extérieur) : $U_d \le 1,40\text{ W/m}^2\text{K}$.
       - `RGE-VOLET-04` (Volets isolants) : $\Delta R > 0,22\text{ m}^2\text{K/W}$ *(Note : `VR-SOLAIRE-BUB-08` = 0,22 ; `VR-ELEC-SOMFY-09` = 0,25 → seul le modèle > 0,22 est éligible selon la règle stricte)*.
     - **Cas 3 — TVA 10,0 % (`TVA-RENO-STD-05`)** : Logement > 2 ans dont les travaux ne répondent pas aux critères techniques RGE.
     - **Cas particulier — Devis multi-taux (ventilation)** : Si un même chantier comporte des lots résidentiels > 2 ans éligibles RGE et un local commercial (ex. `note_03.txt` SCI Tilleuls), le système doit **ventiler les lignes par taux de TVA** (5,5 % et 20 %) ou proposer l'émission de **2 devis/factures distincts** comme demandé dans la note.
5. **Restitution au format des anciens devis & Validation** :
   - Génération d'un document PDF reprenant la structure normalisée des anciens devis :
     - En-tête unifié (`Ateliers Michel - Menuiserie`, Angers, n° de devis incrémental `D2026-XXX`, client, ville).
     - Tableau des ouvrages (`Qté × Désignation`, prix unitaire/total HT) + ligne explicite `Pose et dépose` (jamais omise ou laissée à `-` comme sur `DV31`).
     - Récapitulatif `Total HT`, `TVA (5,5 % / 10 % / 20 %)`, `Total TTC`.
     - **Mentions obligatoires RGE / CGI** injectées automatiquement depuis `Regles_RGE_2026` (`Mention_Obligatoire_Devis`).
     - Case de suivi obligatoire : `Attestation TVA réduite : [À FOURNIR / FOURNIE / NON APPLICABLE]` si TVA < 20 %.
   - Comparaison automatique avec le **budget cible client** s'il est mentionné (alerte si dépassement, ex. `> 6 000 €` pour Mme Pasquier).

---

### Module 3 : Gestion des Partenariats & Alertes d'Expiration

#### 3.1 Objectif
Centraliser les accords commerciaux négociés avec les fournisseurs, garantir l'application des remises et alerter Bruno avant toute expiration.

#### 3.2 Fonctionnalités principales
1. **Annuaire des partenaires & accords** :
   - Fiche par fournisseur (`K-Line`, `Deceuninck`, `Bubendorff`, `Somfy / Bubendorff`, `Millet Portes & Fenêtres`, ainsi que les fournisseurs apparaissant sur les factures/tarifs perso : `KPRO Menuiseries`, `Menuiz'Ouest`, `FenêtrAlu`).
   - Attributs gérés : statut (`Actif` / `Expiré` / `En renégociation`), taux de remise négociée (`%`), date de début et `Date_Fin_Accord`, conditions particulières, historique des factures associées.
2. **Moteur d'alertes d'expiration** :
   - Déclenchement automatique de notifications sur le tableau de bord et dans le « Brief du matin » selon des seuils paramétrables :
     - **J-60** : Information (« Accord à renouveler prochainement »).
     - **J-30** : Alerte modérée (« Préparer la renégociation »).
     - **J-7** : Alerte critique.
     - **Date dépassée (`Accord_Actif = Non`)** : Statut **Expiré** (ex. `Millet Portes & Fenêtres`, expiré le `2026-06-30` avec remise ramenée à `0 %`).
3. **Impact opérationnel en temps réel** :
   - Lorsqu'un devis inclut un produit d'un fournisseur dont l'accord est expiré, le copilote affiche un **avertissement explicite** (« Accord expiré : marge calculée sans remise partenaire ») et peut suggérer un produit équivalent d'un partenaire actif.
   - Lors du contrôle d'une facture fournisseur (Module 4), le système vérifie si la remise prévue par l'accord actif a bien été appliquée sur le prix unitaire facturé.

---

### Module 4 : Comptabilité — Entrées & Sorties d'Argent à partir des Factures

#### 4.1 Objectif
Donner à Bruno une visibilité fiable sur ses flux de trésorerie réels (encaissements clients et décaissements fournisseurs) à partir des factures scannées, des devis signés et de l'export comptable.

#### 4.2 Fonctionnalités principales
1. **Gestion des Sorties d'argent (Factures Fournisseurs)** :
   - **Ingestion OCR / Vision** des scans (`.jpg`, `.pdf`), même inclinés ou tachés.
   - **Extraction structurée** : Fournisseur, n° de facture, date, client facturé (contrôle `ATELIERS MICHEL`), lignes (`Réf.`, `Désignation`, `Qté`, `PU HT`), `Total HT`, `TVA 20 %`, `Total TTC`.
   - **Rapprochement catalogue & contrôle tarifaire** :
     - Correspondance automatique des références fournisseurs variées (`FENPVC2V`, `FEN PVC 2V`, `FEN-PVC-2V`) vers le produit canonique du référentiel.
     - Comparaison du `PU HT` facturé avec le prix d'achat attendu (net de remise accord fournisseur) et alerte en cas d'écart.
   - **Suivi du statut de règlement & des avoirs** :
     - Détection des tampons/annotations manuscrites : `Payée` (avec mode et date si présents, ex. `payé chq 12/03`), `En attente de paiement`, ou **`À vérifier / Avoir attendu`** (cas `voir avoir` sur les factures `FA5369` Menuiz'Ouest et `FA9615` FenêtrAlu).
2. **Gestion des Entrées d'argent (Facturation Clients & Encaissements)** :
   - Suivi de la chaîne `Devis Signé` → `Facture Client émise` (totale ou échelonnée, ex. `facturer en 2 fois` pour SCI Les Tilleuls) → `Encaissement`.
   - Import et normalisation de l'**export CSV du cabinet comptable** (`latin-1`, séparateur `;`, décimales `,`).
   - Rapprochement automatique (par client, montant, n° de devis/facture) pour distinguer le **CA signé** du **CA réellement encaissé** et identifier les impayés ou retards de paiement.
3. **Tableau de bord financier** :
   - Balance **Entrées vs Sorties** mensuelle et cumulée (HT et TTC).
   - Suivi de la TVA collectée (5,5 % / 10 % / 20 %) vs TVA déductible (20 % sur achats fournisseurs).
   - Calcul de la **marge réelle par chantier** en croisant : `CA encaissé - Coût achats fournisseurs - Coût MO réelle (heures réelles du planning poses)`.

---

## 5. Exigences Techniques & Non-Fonctionnelles (MOE)

### 5.1 Architecture technique recommandée
- **Front-end** : Application web responsive (React, Vue ou JS moderne) comportant 5 vues principales : *Tableau de bord*, *Pré-devis (Notes → Devis)*, *Référentiel & Partenariats*, *Comptabilité & Factures*, *Alertes & Brief du matin*.
- **API Back-end** : API REST documentée (FastAPI ou Express, schéma OpenAPI), validation stricte des schémas de données (Pydantic / Zod).
- **Persistance** :
  - **Base SQL** (PostgreSQL ou SQLite en MVP) pour les données transactionnelles (devis, factures, flux comptables, planning, utilisateurs).
  - **Graphe de connaissances** (base graphe ou modélisation relationnelle/graphe interrogeable) pour les produits, règles RGE/TVA, accords et relations d'éligibilité.
- **Brique IA / Agentique** :
  - LLM appelé par API avec **tool-calling** (requêtes SQL + traversée du graphe) pour le parsing des notes de chantier, le RAG sourcé (« Question au référentiel ») et l'OCR/Vision sur les factures scannées.
  - **Zéro hallucination sur les prix** : tous les calculs arithmétiques (remises, marges, majorations MO, TVA, TTC) sont exécutés par du **code déterministe testé unitairement**, jamais par le LLM.

### 5.2 Qualité, Tests & Critères d'Acceptation
- **Tests unitaires obligatoires** sur le moteur de calcul :
  - Non-régression sur les 9 règles RGE/TVA (`RGE-FEN-01` à `MAJ-CHNT-CENTRE-09`).
  - Vérification des calculs de marge (référentiel vs `tarifs perso`) et des arrondis HT/TVA/TTC.
  - Vérification du blocage/alerte sur accord expiré (`Millet Portes & Fenêtres`).
- **Tests end-to-end (E2E) obligatoires** (Playwright recommandé) couvrant les parcours critiques dans un navigateur réel, sur l'application complète lancée via Docker :
  - *Note de chantier → Pré-devis → Validation par Bruno → Génération du PDF* (dont le contrôle de la ligne `Pose et dépose` et des mentions RGE).
  - Blocage de l'envoi d'un devis non validé (garde-fou Human-in-the-Loop).
  - Affichage des alertes CRM (TVA 5,5 % sans attestation, doublons, devis sans réponse) et des alertes d'expiration d'accords fournisseurs.
  - Import d'une facture fournisseur scannée et de l'export CSV comptable, puis mise à jour du tableau de bord financier.
- **Preuve & Mesure** :
  - Chronométrage mesurable du parcours complet *Note de chantier → Pré-devis validé* (objectif < 10 min vs 75 min initialement).
  - Chaque réponse du copilote ou ligne de devis doit afficher la **source exacte** (code règle, ligne catalogue, n° facture).

### 5.3 Déploiement & Conteneurisation (Docker)
- **Conteneurisation complète** : chaque brique (front-end, API back-end, base de données, et le cas échéant la base graphe) dispose de son propre `Dockerfile` ; l'ensemble est orchestré par un fichier `docker-compose.yml`.
- **Environnements** : un même jeu d'images pour le développement local, la recette et la production, seule la configuration change (variables d'environnement via fichier `.env`, jamais versionné).
- **Données persistantes** : volumes Docker dédiés pour la base SQL et les fichiers importés (scans, notes, PDF générés).
- **Secrets** : clés d'API LLM et identifiants de base de données injectés par variables d'environnement / secrets, jamais inscrits dans les images ni dans le dépôt.
- **Démarrage en une commande** : `docker compose up` doit suffire à lancer l'application complète, données de référence chargées, et la rendre accessible par son URL unique.

### 5.4 Intégration & Déploiement Continus (CI/CD via GitHub Actions)
- **Hébergement du code** sur GitHub, avec branche `main` protégée : toute modification passe par une Pull Request.
- **Pipeline d'intégration continue (CI)** déclenché à chaque Pull Request et à chaque push sur `main` :
  1. Lint et vérification du formatage (front-end et back-end) ;
  2. Exécution des tests unitaires du moteur de calcul ;
  3. Build des images Docker ;
  4. Lancement de l'application via `docker compose` puis exécution des **tests E2E** ;
  5. Publication des rapports de tests (et captures/vidéos Playwright en cas d'échec) comme artefacts du pipeline.
- **Règle de fusion** : une Pull Request ne peut être fusionnée que si l'ensemble du pipeline est au vert.
- **Déploiement continu (CD)** : après fusion sur `main`, les images Docker sont construites, taguées (n° de version / SHA du commit) et publiées sur un registre (ex. GitHub Container Registry), puis déployées automatiquement sur l'environnement cible.
- **Retour arrière** : possibilité de redéployer rapidement la version précédente à partir de son tag d'image.

---

## 6. Points d'Attention & Risques Identifiés (À trancher en comité MOA/MOE)

1. **Harmonisation des deux grilles tarifaires** : Les prix de `2-Referentiels-Ateliers-Michel.xlsx` diffèrent parfois de `tarifs perso` dans `SUIVI DEVIS 2026` (ex. Fenêtre PVC 2v à `435 €` HT + pose à part dans le référentiel vs `612 €` dans `tarifs perso` ; fournisseurs différents : `Deceuninck`/`K-Line` vs `KPRO`/`Menuiz'Ouest`/`FenêtrAlu`). Bruno doit valider la table de correspondance canonique.
2. **Disponibilité de l'export comptable CSV** : Le fichier `02-Comptabilite` décrit dans `LISEZ-MOI.txt` n'est pas présent dans le pack actuel ; un jeu de test réel ou fictif au format `latin-1` / `;` / `,` doit être fourni pour valider le rapprochement des entrées d'argent.
3. **Gestion de la pose sur les anciens devis** : Certains devis historiques (`DV31`) ne détaillent pas la pose. Le nouveau module doit rendre la ligne `Pose et dépose` **obligatoire** (même si offerte/incluse à 0 € avec mention explicite).
