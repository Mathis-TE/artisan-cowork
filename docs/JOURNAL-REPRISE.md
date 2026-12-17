# Journal de reprise : copilote des Ateliers Michel

À lire en premier par toute personne, ou toute session Claude, qui reprend le travail. Ce journal décrit l'état
au **mercredi 16 décembre 2026, soir**. Mettez-le à jour à chaque fin de session : il évite de tout relire pour
retrouver le contexte.

## 1. Le projet en deux phrases

Projet étudiant HETIC (MD5). C'est un copilote pour **Bruno**, menuisier RGE des Ateliers Michel :
- un **pipeline d'affaires** de type CRM, avec des notes de chantier tapées, importées, photographiées ou dictées ;
- un **devis assisté** : le LLM extrait les produits et le contexte, le moteur calcule, Bruno valide ligne par
  ligne, puis le PDF est produit ;
- les factures fournisseurs scannées, la comptabilité et le planning des poses ;
- un **graphe Neo4j** qui porte le référentiel (produits, fournisseurs, règles TVA et RGE, majorations).

**Échéance : une vidéo de démonstration de 10 minutes, à rendre vendredi 18 décembre 2026 à 23 h 59.**

## 2. Règles de travail (à respecter)

- Répondre et écrire **en français, avec les accents**.
- **Aucune mention de Claude dans les commits ni dans les PR**, et pas de ligne `Co-Authored-By`. C'est une demande
  explicite de l'utilisateur.
- **Ne jamais afficher les secrets du `.env`** : citer seulement les noms de variables. Variables présentes :
  - `GROQ_API_KEY`, `MISTRAL_API_KEY`, `GEMMINI_API_KEY`, `OPEN_ROUTER_API_KEY`, `HuggingFace_key` ;
  - `LLM_FOURNISSEUR` et `Gemini_model`. Neo4j tourne sans mot de passe en local (`NEO4J_AUTH: none`).
- Demander avant toute action irréversible ou visible des autres : push, force-push, suppression d'une branche
  distante, `docker volume rm`.
- Ne pas arrêter les conteneurs des autres projets Docker de la machine.
- Principe central du code : **le LLM extrait, il ne calcule jamais**.
  - Les montants et la TVA sortent de `MoteurChiffrage` (`domaines/devis/chiffrage.py`), un moteur déterministe.
  - Un contexte TVA inconnu bloque la TVA, et une question est posée à Bruno.
  - Ne pas modifier `agent.py`, `tva.py`, `pricing.py` ni `ontologie.py` sans raison forte.

## 3. Lancer et tester

```bash
docker compose up -d --build              # front http://localhost:3000, API /api, Neo4j Browser http://localhost:7474
```

- Le fournisseur LLM se choisit dans `.env` avec `LLM_FOURNISSEUR`, qui vaut `groq` (recommandé) ou `ollama`
  (qwen3:8b, lent et moins juste). Après un changement, lancer `docker compose up -d --build backend` :
  `restart` ne suffit pas, à cause d'un `lru_cache`.
- **Groq** : le modèle est `openai/gpt-oss-120b`.
  - Offre gratuite : 100 requêtes par jour et **8 000 jetons par minute**. Une extraction coûte environ 2 200 jetons.
  - La transcription utilise whisper-large-v3-turbo ; l'OCR utilise `qwen/qwen3.8-27b`.
- **Mistral OCR** répond 402 (« You need a subscription ») tant que la facturation du compte Mistral n'est pas
  activée. Le code bascule alors automatiquement sur Groq.

**Tests du backend.** Ils tournent dans l'image Docker, avec Neo4j démarré :

```bash
cd backend
docker run --rm --network copilote-ateliers-michel_default -e NEO4J_TEST_URI=bolt://neo4j:7687 \
  -v "$PWD/app:/app/app:ro" -v "$PWD/tests:/app/tests:ro" -w /app copilote-ateliers-michel-backend \
  python -m pytest -q -p no:cacheprovider
```

Résultat attendu : 192 passed, 33 skipped (tests `docs/`), 9 xfailed. Après une modification de
`requirements.txt`, lancer `docker compose build backend`.

**Tests du frontend :**

```bash
cd frontend
npm test            # vitest : 15 tests
npm run build
npx playwright test # e2e sur http://localhost:3000, pile Docker lancée : 14 tests
```

## 4. État des branches

| Branche | État |
| :--- | :--- |
| `main` | 9027f57, à jour avec origin. |
| **`feature/parcours-devis-assiste`** | **Branche de travail.** 16 commits au-dessus de main, **non poussée**. Tout est vert. |
| `docs/benchmark-modeles` | 3c4cd47 : benchmark OpenRouter contre Groq (gpt-oss-120b retenu). Non poussée. |
| stash `style neo4j browser (grass + doc)` | `docs/neo4j-browser.grass` et une modification de `docs/ontologie_graphe.md`, en attente. |

Documents de référence de la branche :
- **conception** : `docs/superpowers/specs/2026-12-16-parcours-devis-assiste-design.md` ;
- **plan** : `docs/superpowers/plans/2026-12-16-parcours-devis-assiste.md` (11 tâches, toutes faites) ;
- **scénario vidéo** : `docs/demo/scenario-video.md`, avec les fichiers de démo dans `docs/demo/`.

## 5. Ce qui a été construit (branche feature/parcours-devis-assiste)

### Backend (`backend/app/`)

> **Branche `refactor/backend-oo` (18/12)** : le backend est réorganisé en domaines orientés objet (routes, service,
> dépôts), sans changement de comportement. Les chemins ci-dessous sont ceux de cette organisation. Lire
> `docs/architecture-backend.md` avant de modifier le backend.

- `models.py` :
  - `Client`, `Affaire`, `Note` ;
  - `Affaire` porte une phase : contact, visite, devis_a_faire, devis_envoye, signe ou perdu ;
  - `Affaire` porte aussi un contexte nullable : logement_plus_2ans, local_pro, etage, sans_ascenseur,
    acces_difficile, zone_abf, depose_integrale, annee_construction ;
  - `Devis.affaire_id` et `Devis.notes_ids` ;
  - `FactureFournisseur`, `FactureLigne`, `MouvementComptable`, `PlanningPose`.
- `imports/affaires.py` : crée 4 affaires (Gaudin, Pasquier, SCI Tilleuls, Rouxel) à partir de
  `data/05-Notes-de-chantier`, sans doublon d'un démarrage à l'autre.
- `domaines/affaires/` (`ServiceAffaires`, `ServiceNotes`, `AssistantDevis`) :
  - CRUD des affaires, des phases, du contexte et des notes ;
  - `POST /affaires/{id}/brouillon-devis`, avec `notes_ids` (absent = toutes les notes, `[]` = aucune),
    `complement`, `reponses` et `extraction`. Renvoyer `extraction` permet de recalculer sans rappeler le LLM ;
  - `POST /affaires/{id}/devis` : validation par Bruno. Renvoie 409 si le contexte TVA est incomplet ;
  - `POST /affaires/{id}/notes/photo` et `/notes/vocal` : renvoient un texte proposé, rien n'est enregistré
    avant relecture.
- `copilote/extraction_notes.py` :
  - extraction structurée, chaque élément justifié par une citation de la note ;
  - nouvelle tentative après un 429 Groq ;
  - repli sur les alias de Daryl (`copilote/alias.py`).
- `domaines/affaires/assistant.py` :
  - `AssistantDevis.construire` : le contexte de la fiche l'emporte sur celui de la note ;
  - majorations ACCES-08, CENTRE-09 et DEPOSE-07 ;
  - TVA bloquée si le contexte est inconnu ;
  - sources citées.
- `ia/` : `ocr.py` (`LecteurAvecRepli` : Mistral, puis vision Groq) et `transcription.py` (`WhisperGroq`).
- `domaines/factures/extraction.py` : lecture LLM d'une facture, contrôle du calcul, écart par rapport à l'accord,
  statut de paiement.
- `imports/metier.py` : CSV de la comptabilité, planning Excel, ancien suivi des devis.
- `domaines/planning/`, `domaines/comptabilite/`, `domaines/factures/` :
  - `GET /crm/planning`, `GET /comptabilite/synthese`, `POST /comptabilite/import-csv` ;
  - `GET /factures-fournisseurs`, `POST /factures-fournisseurs/scanner`.

### Frontend (`frontend/src/`)

- Pages :
  - `Affaires.tsx` : kanban ;
  - `ClientFiche.tsx` : notes en saisie, fichier texte, photo ou vocal ;
  - `DevisRevue.tsx` : questions, revue, cases « Vérifié », sources, discussion avec le copilote (`CopiloteDevis`),
    puis le PDF par impression ;
  - `Factures.tsx`, `Comptabilite.tsx`, `Planning.tsx`, `Dashboard.tsx` : branchées sur l'API.
- `PreDevis.tsx`, la démo figée, a été supprimée. `data/demo.ts` ne garde que `AUJOURDHUI`, la date de la démo
  (15/12/2026).

### Cohérence métier (ajouté le 17/12)

- **Factures → compta** : une facture scannée au calcul juste devient une écriture d'achat (journal AC,
  `source_import="scan"`), mise à jour à chaque nouveau scan. Si le cabinet l'a déjà saisie, rien n'est ajouté. Un
  import CSV ultérieur remplace l'écriture du scan, car le cabinet fait foi. Champ `comptabilisee` dans l'API :
  `export`, `scan` ou `null`. Code : `JournalAchats.comptabiliser` (`domaines/comptabilite/journal_achats.py`), `imports/metier.importer_csv_compta`.
- **Alertes** : toutes calculées depuis la base, une classe par source dans `domaines/alertes/sources.py`, et plus
  aucune donnée de démo.
  Le bouton de chaque alerte ouvre la page concernée. Elles couvrent :
  - les factures : totaux faux (critique), avoir attendu, écart de tarif > 5 %, lignes hors catalogue ;
  - les devis sans réponse depuis plus de 15 jours ;
  - les dérives de pose ≥ 10 % sur au moins 3 poses ;
  - celles qui existaient déjà : accords fournisseurs et attestations de TVA.
- **Catalogue modifiable** (option 1 : la base fait foi, l'Excel ne sert qu'au premier chargement) :
  - `POST`, `PUT` et `DELETE /api/produits`, plus `GET /api/referentiel/choix`, dans `domaines/referentiel/` ;
  - chaque changement resynchronise les nœuds Produit du graphe (`graph/produits.py`) : propriétés, catégorie,
    fournisseur, puis éligibilités RGE recalculées ;
  - si Neo4j ne répond pas, la modification est annulée (503) ;
  - la suppression est refusée (409) si le produit figure dans un devis ou une facture ;
  - au démarrage, l'API réaligne le graphe sur la base. Le backend attend la fin de `graph-init`
    (`depends_on: service_completed_successfully`).

### Plateforme sans Excel (ajouté le 17/12)

Principe : **les fichiers Excel ne servent qu'à l'import de départ, une seule fois.** Ensuite, Bruno ne travaille que
dans la plateforme.
- **Planning** :
  - poses modifiables (`POST`, `PUT` et `DELETE /api/crm/planning/poses`), avec une semaine vide pour une pose à
    planifier ;
  - saisie des heures réelles et des incidents (« SAV ») ;
  - `PlanningPose.affaire_id`.
- **Cycle d'une affaire** (`CycleAffaire`, `domaines/affaires/cycle.py`) :
  - un devis signé ou perdu fait passer l'affaire en phase « signe » ou « perdu », et l'inverse ;
  - une affaire signée crée une pose « à planifier » par ligne du devis, une seule fois, avec les heures du devis.
- **Historique des devis** (`imports/suivi_devis.py`) :
  - les 95 devis du tableur « SUIVI DEVIS 2026 » sont importés au premier démarrage, avec `Devis.origine =
    "suivi_excel"`, sans lignes, et une `remarque` ;
  - un statut vide devient « en_attente », avec la remarque « statut absent du suivi », et ressort dans l'alerte
    « devis de l'ancien suivi sans statut » ;
  - la numérotation continue après l'historique.
- **Accords fournisseurs** : `PUT /api/accords/{id}` ; le graphe est resynchronisé (`graph/accords.py`), y compris au
  démarrage.
- **Alertes de devis regroupées** : « N devis sans réponse depuis plus de 15 jours » et « N devis de l'ancien suivi
  sans statut ».
- **Correctif** : deux validations simultanées prenaient le même numéro de devis (erreur 500). Un verrou
  (classe `Numerotation`, `domaines/devis/service.py`) le règle, car l'API tourne dans un seul processus. Si plusieurs workers uvicorn
  sont un jour ajoutés, il faudra une vraie séquence en base.
- **Pipeline** (18/12) : glisser-déposer des cartes, vue Kanban ou Liste (retenue par le navigateur), recherche.
  Seule la colonne « Signé » affiche un total : celui des devis signés (`devis_total_ht` dans l'API des affaires).
  Le budget évoqué dans les notes n'est qu'une estimation : il reste sur la carte, préfixé de « ~ ».
- **Reste en lecture seule, volontairement** : les règles TVA et RGE (réglementaires). Les fournisseurs se créent
  encore seulement par le référentiel initial.

## 6. Décisions prises en cours de route (à connaître)

- La validation envoie le contexte confirmé par Bruno et l'enregistre dans l'affaire.
- Les **questions de contexte** (âge du logement, local professionnel) bloquent la TVA et la validation. Les
  **points à vérifier** (par exemple une fenêtre cintrée) ne bloquent rien.
- « Recalculer » réutilise l'extraction précédente, pour économiser le quota.
- `?copilote=false` sur brouillon-devis sert aux tests e2e : il force le repli déterministe.
- Le scan d'une facture exige le copilote (503 sinon). Pas de repli basé sur le nom du fichier.
- Un fournisseur inconnu sur une facture n'est pas créé dans le référentiel.
- Un devis validé depuis une affaire passe au statut « envoye » et fait passer l'affaire en phase devis_envoye.

## 7. Reste à faire (par priorité)

1. **Avant de filmer** : la base de démo a été remise à zéro le 17/12, en fin de journée. Elle contient les 4 affaires en
   phase Visite, les 95 devis historiques du tableur de suivi (le premier nouveau devis sera D2026-096), aucune
   facture, la comptabilité et 109 poses.
   - Si des essais la salissent de nouveau : `docker compose down`, puis
     `docker volume rm copilote-ateliers-michel_backend-data`, puis `docker compose up -d`.
   - Vérifier que `LLM_FOURNISSEUR=groq`, puis suivre `docs/demo/scenario-video.md`.
2. Pousser `feature/parcours-devis-assiste` et ouvrir la PR vers main, **avec l'accord de l'utilisateur**.
3. Facultatif : une relecture indépendante de toute la branche (seule une relecture par l'auteur a été faite).
4. Points mineurs reportés :
   - le copilote dit « Sw à vérifier » alors que le moteur applique 5,5 % : il manque la donnée Sw dans le
     référentiel ;
   - l'écart de tarif d'une facture est comparé au prix catalogue même si le fournisseur facturé est différent,
     ce qui donne des écarts négatifs déroutants ;
   - la note vocale ne se fait qu'au micro, sans envoi de fichier audio ;
   - le compteur d'alertes du menu ne se met à jour qu'au rechargement de la page ;
   - la création d'un nouveau fournisseur n'existe pas encore dans l'interface : les produits et les accords se
     modifient, mais seulement pour les fournisseurs du référentiel initial.
5. **Les tests e2e écrivent dans la base de démo** (devis, affaires, produit de test supprimé à la fin). Remettre la
   base à zéro après les avoir lancés, et avant de filmer.
6. En attente de décision :
   - pousser `docs/benchmark-modeles` ;
   - restaurer le stash du style Neo4j Browser ;
   - activer la facturation Mistral si l'on veut Mistral OCR.
7. Sécurité : un jeton `HuggingFace_key` est apparu dans une sortie lors d'une session précédente. **Le révoquer**
   s'il ne l'a pas déjà été.
