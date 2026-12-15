# Propositions de Modélisation & Architecture — Copilote « Ateliers Michel »

Ce document présente les premières propositions graphiques (en **Mermaid**) pour la modélisation des données et l'architecture technique du projet, en cohérence avec le [cahier_des_charges_fonctionnel.md](file:///home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/2380a66c-5889-44ad-9d90-eaa15df5e8a7/cahier_des_charges_fonctionnel.md).

---

## 1. Modèle Relationnel de la Base SQL (`erDiagram`)

Ce schéma couvre les données transactionnelles des 4 modules : **CRM & Notes**, **Devis & Pose**, **Partenariats** et **Comptabilité**.

```mermaid
erDiagram
    CLIENTS ||--o{ CHANTIERS : "possede"
    CHANTIERS ||--o{ NOTES_CHANTIER : "genere"
    CHANTIERS ||--o{ DEVIS : "concerne"
    NOTES_CHANTIER ||--o| DEVIS : "alimente"
    DEVIS ||--|{ DEVIS_LIGNES : "contient"
    DEVIS ||--o{ PLANNING_POSES : "planifie"
    DEVIS ||--o{ MOUVEMENTS_COMPTABLES : "genere_entree"

    FOURNISSEURS ||--o{ ACCORDS_FOURNISSEURS : "signe"
    FOURNISSEURS ||--o{ PRODUITS_REFERENTIEL : "fournit"
    FOURNISSEURS ||--o{ FACTURES_FOURNISSEURS : "emet"
    PRODUITS_REFERENTIEL ||--o{ DEVIS_LIGNES : "reference"
    PRODUITS_REFERENTIEL ||--o{ FACTURES_LIGNES : "rapproche"
    FACTURES_FOURNISSEURS ||--|{ FACTURES_LIGNES : "detaille"
    FACTURES_FOURNISSEURS ||--o{ MOUVEMENTS_COMPTABLES : "genere_sortie"

    CLIENTS {
        int id PK
        string nom
        string type_client
        string telephone
        string email
    }

    CHANTIERS {
        int id PK
        int client_id FK
        string adresse
        string ville
        int annee_construction
        boolean est_local_pro
        int etage
        boolean sans_ascenseur
        boolean acces_difficile
        boolean zone_abf
    }

    NOTES_CHANTIER {
        int id PK
        int chantier_id FK
        string source_type
        text contenu_brut
        jsonb entites_extraites
        string statut_note
        datetime created_at
    }

    DEVIS {
        int id PK
        string numero_devis UK
        int chantier_id FK
        int note_id FK
        date date_emission
        string statut
        int nb_relances
        decimal total_ht
        decimal total_ttc
        boolean attestation_tva_fournie
        boolean valide_par_bruno
    }

    DEVIS_LIGNES {
        int id PK
        int devis_id FK
        string produit_ref FK
        string designation
        int quantite
        decimal pu_achat_ht
        decimal coef_marge
        decimal pu_vente_ht
        decimal taux_tva
        string code_regle_rge
        decimal heures_pose
        decimal majoration_mo_pct
    }

    PLANNING_POSES {
        int id PK
        int devis_id FK
        string semaine
        string jour
        string equipe
        string ouvrage
        decimal heures_prevues
        decimal heures_reelles
        string note_incident
    }

    FOURNISSEURS {
        int id PK
        string nom UK
        jsonb alias_factures
    }

    ACCORDS_FOURNISSEURS {
        int id PK
        int fournisseur_id FK
        boolean accord_actif
        decimal remise_negociee_pct
        date date_fin_accord
    }

    PRODUITS_REFERENTIEL {
        string ref_produit PK
        int fournisseur_id FK
        string categorie
        string designation
        decimal prix_achat_ht
        decimal coef_marge
        decimal temps_pose_heures
        decimal taux_horaire_pose_ht
        decimal coef_uw_thermique
    }

    FACTURES_FOURNISSEURS {
        int id PK
        int fournisseur_id FK
        string numero_facture
        date date_facture
        decimal total_ht
        decimal tva_20
        decimal total_ttc
        string statut_paiement
        string mention_manuscrite
        string chemin_scan
    }

    FACTURES_LIGNES {
        int id PK
        int facture_id FK
        string ref_fournisseur_brute
        string produit_ref_canonique FK
        int quantite
        decimal pu_ht_facture
        decimal ecart_accord_ht
    }

    MOUVEMENTS_COMPTABLES {
        int id PK
        string sens
        date date_operation
        decimal montant_ht
        decimal montant_ttc
        int devis_id FK
        int facture_fournisseur_id FK
        string source_import
    }
```

---

## 2. Ontologie du Graphe de Connaissances (`flowchart LR`)

Ce graphe formalise le savoir métier de Bruno ([2-Referentiels-Ateliers-Michel.xlsx](file:///home/antigravity/upload/2-Referentiels-Ateliers-Michel.xlsx)) pour permettre au moteur de règles et au GraphRAG de justifier chaque décision avec sa source exacte.

```mermaid
flowchart LR
    subgraph Catalogue ["Catalogue & Fournisseurs"]
        P["Produit (ex: KL-BAIE-ALU-02, Uw 1.40)"]
        Alias["Alias Facture (ex: BAIE ALU 240)"]
        F["Fournisseur (ex: K-Line, Millet)"]
        Acc["Accord Partenariat (Remise %, Date fin)"]
    end

    subgraph Regles ["Règles RGE, TVA & Majorations"]
        RGE["Règle RGE / TVA (ex: RGE-BAIE-02 -> 5.5%)"]
        TVA10["TVA Rénov Std (TVA-RENO-STD-05 -> 10%)"]
        TVA20["TVA Neuf / Pro (TVA-NEUF-AGENC-06 -> 20%)"]
        MAJ["Majoration MO (ex: MAJ-CHNT-ACCES-08 -> +15%)"]
    end

    subgraph Contexte ["Contexte Chantier"]
        Log["Logement > 2 ans"]
        Pro["Local Commercial / Neuf < 2 ans"]
        Contr["Contrainte (3e sans ascenseur / Dépose bois)"]
    end

    Alias -->|"CORRESPOND_A"| P
    P -->|"FOURNI_PAR"| F
    F -->|"DISPOSE_DE"| Acc
    P -->|"ELIGIBLE_SI (Uw <= 1.40)"| RGE
    Log -->|"ACTIVE_SI_RGE"| RGE
    Log -->|"SINON_ACTIVE"| TVA10
    Pro -->|"IMPOSE"| TVA20
    Contr -->|"DECLENCHE"| MAJ
```

---

## 3. Schéma d'Architecture Technique (`flowchart TD`)

Architecture en 3 couches découplées garantissant qu'**aucun calcul financier n'est confié au LLM** (tout passe par le moteur déterministe).

```mermaid
flowchart TD
    User(["Bruno / Équipe Ateliers Michel"]) --> Front

    subgraph Front ["Front-End Web (React / Vue)"]
        UI_CRM["Vue Tableau de Bord CRM"]
        UI_Devis["Vue Copilote Pré-Devis & Validation"]
        UI_Part["Vue Partenariats & Référentiel"]
        UI_Compta["Vue Comptabilité & Scans Factures"]
    end

    Front -->|"API REST JSON (HTTPS)"| API

    subgraph API ["Back-End API (FastAPI / Express)"]
        Router["Routeur REST + Validation Schémas (Pydantic / Zod)"]
        
        subgraph Core ["Couche Métier Déterministe (Testée unitairement)"]
            Engine_Prix["Moteur Calcul Prix, Marge Bruno & Remises"]
            Engine_TVA["Moteur Règles RGE / TVA & Mentions CGI"]
            Engine_Alert["Détecteur Anomalies & Expirations Accords"]
            PDF_Gen["Générateur Devis PDF (Modèle Ateliers Michel)"]
        end

        subgraph AI ["Couche IA & Agentique (Appels API LLM)"]
            NER["Extracteur NER (Notes de chantier -> JSON)"]
            OCR["Pipeline OCR / Vision (Scans JPG -> Lignes + Tampons)"]
            RAG["Assistant GraphRAG (Questions sourcées)"]
        end
    end

    Router --> Core
    Router --> AI
    AI -->|"Tool Calling"| Core

    subgraph Data ["Couche Données & Stockage"]
        SQL[("Base SQL (PostgreSQL / SQLite)")]
        Graph[("Graphe de Connaissances (Neo4j / NetworkX)")]
        Files[("Stockage Fichiers (Scans JPG, Devis PDF, CSV)")]
    end

    Core --> SQL
    Core --> Graph
    AI --> Graph
    OCR --> Files
    PDF_Gen --> Files
```

---

## 4. Flux de Génération d'un Devis depuis une Note de Chantier (`sequenceDiagram`)

Ce diagramme illustre la logique exacte d'exécution du cas d'usage principal, incluant la **validation humaine obligatoire**.

```mermaid
sequenceDiagram
    actor Bruno
    participant Front as Interface Web
    participant API as Back-End API
    participant LLM as Extracteur IA (NER)
    participant Graph as Graphe & Moteur Règles
    participant SQL as Base SQL

    Bruno->>Front: Charge une note de chantier (texte ou vocal)
    Front->>API: POST /notes-chantier
    API->>SQL: Enregistre la note (statut: a_analyser)
    API->>LLM: Extrait entités (client, année, accès, ouvrages, incertitudes)
    LLM-->>API: JSON structuré + alertes (ex: "fenêtre cintrée hors catalogue")
    API->>Graph: Vérifie éligibilité RGE, TVA (5.5/10/20%), accords actifs, majorations MO
    Graph-->>API: Règles applicables + sources (ex: RGE-FEN-01, MAJ-CHNT-ACCES-08)
    API->>API: Calcule prix HT, marge Bruno, pose majorée, TVA, TTC (code déterministe)
    API-->>Front: Retourne le pré-devis chiffré + alertes + sources
    Front-->>Bruno: Affiche le pré-devis pour contrôle
    Note over Bruno,Front: Garde-fou : Bruno vérifie et ajuste si besoin
    Bruno->>Front: Clique sur "Valider et générer PDF"
    Front->>API: POST /devis/{id}/valider
    API->>SQL: Met à jour statut devis ("envoye" / "brouillon")
    API-->>Front: Devis PDF conforme (avec mentions CGI & suivi attestation)
```

---

## 5. Cycle de Vie d'un Devis dans le CRM (`stateDiagram-v2`)

Normalisation des états hétérogènes constatés dans `SUIVI DEVIS 2026 v3 FINAL (2).xlsx`.

```mermaid
stateDiagram-v2
    [*] --> Note_Chargee : Upload note de chantier
    Note_Chargee --> Incomplete : Infos manquantes ou hors catalogue
    Incomplete --> Pre_Devis : Complété par Bruno
    Note_Chargee --> Pre_Devis : Extraction complète
    Pre_Devis --> Brouillon : Validé techniquement
    Brouillon --> Envoye : PDF généré et envoyé au client
    Envoye --> En_Attente : Attente retour / MaPrimeRénov
    Envoye --> Relance : Sans réponse > N jours
    En_Attente --> Relance : Relance manuelle ou auto
    Relance --> A_Refaire : Client demande modification
    A_Refaire --> Envoye : Nouvelle version envoyée
    Envoye --> Signe : Accord client
    Relance --> Signe : Accord client
    Envoye --> Perdu : Refus client
    Relance --> Perdu : Sans suite
    Signe --> Pose_Planifiee : Création ligne Planning Poses
    Pose_Planifiee --> Facture_Encaissee : Rapprochement Compta CSV
    Facture_Encaissee --> [*]
```
