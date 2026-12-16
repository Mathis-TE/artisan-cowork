# Parcours affaire → notes → devis assisté → PDF : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**But :** Bruno suit ses affaires dans un pipeline et ajoute ses notes par texte, photo ou voix. Le copilote en tire un devis chiffré par le moteur, avec ses sources. Bruno le revoit, en discute avec le copilote, le valide, puis l'imprime en PDF. Les factures fournisseurs, la comptabilité et le planning sont repris de Daryl.

**Architecture :**
- Nouvelles tables SQLAlchemy : `Client`, `Affaire` et `Note`, plus les tables métier de Daryl.
- Nouveau routeur `routes_affaires.py`.
- L'extraction des notes est une fonction pure : elle reçoit un « appelant LLM » injecté, ce qui permet de la tester sans modèle. Elle renvoie un `PreDevisIn` accompagné de ses justifications et de ses questions.
- Les montants viennent toujours de `routes._calculer`, c'est-à-dire du moteur existant.
- Le front React ajoute les pages pipeline, fiche client et revue du devis. Il retire les données de démonstration.

**Technologies :** FastAPI, SQLAlchemy 2, pydantic 2, LangChain (`with_structured_output`), `mistralai` (OCR), `groq` (Whisper), React 19 et react-router 7, Vitest, Playwright.

**Conception :** `docs/superpowers/specs/2026-12-16-parcours-devis-assiste-design.md`

## Contraintes globales

- Ne pas modifier `backend/app/copilote/agent.py`, `backend/app/engine/tva.py`, `backend/app/engine/pricing.py` ni `backend/app/graph/ontologie.py`.
- **Le LLM ne produit jamais un montant ni un taux.** Tout montant affiché vient de `routes._calculer(payload: schemas.PreDevisIn, db, jour)`.
- **Âge du logement ou usage professionnel inconnu** : pas de TVA ni de TTC dans la réponse, et une question est ajoutée.
- Phases d'affaire, exactement : `contact`, `visite`, `devis_a_faire`, `devis_envoye`, `signe`, `perdu`.
- Origines de note, exactement : `saisie`, `fichier`, `photo`, `vocal`.
- Modèles : OCR `mistral-ocr-latest` (`MISTRAL_API_KEY`), transcription `whisper-large-v3-turbo` (`GROQ_API_KEY`). Aucune clé n'est jamais affichée ni commitée.
- Pas de repli « d'après le nom du fichier » pour les factures (`FACTURES_SCANS_CONNUS` de Daryl n'est pas repris). Les factures ne sont pas chargées au seed.
- La charte de la PR #37 s'applique : les composants de `frontend/src/components/ui.tsx` et `AppLayout`.
- Les commits ne portent **aucune** ligne `Co-Authored-By` ni aucune mention de Claude.
- Tests backend, dans le conteneur jetable :
  ```bash
  cd backend && docker run --rm --network copilote-ateliers-michel_default -e NEO4J_TEST_URI=bolt://neo4j:7687 \
    -v "$PWD/app:/app/app:ro" -v "$PWD/tests:/app/tests:ro" -w /app copilote-ateliers-michel-backend \
    python -m pytest -q -p no:cacheprovider
  ```
  Après tout changement de `requirements.txt`, lancer d'abord `docker compose build backend`.
- Tests front : `cd frontend && npm test && npm run build`. Tests e2e : `npm run test:e2e`, avec la pile Docker lancée.

## Points de vigilance pour la revue

1. **Une note sans aucun produit reconnu** (par exemple « rappeler le client »). Le brouillon doit renvoyer zéro ligne et une question, sans erreur 500 ni appel au moteur avec une liste vide (`PreDevisIn` exige au moins une ligne). Test dans la tâche 5.
2. **Un LLM qui renvoie une référence hors catalogue ou une quantité nulle.** La ligne doit être écartée et transformée en question. Test dans la tâche 4.
3. **Un brouillon régénéré après une réponse de Bruno.** Le contexte répondu doit être enregistré dans l'affaire et l'emporter sur l'extraction aux appels suivants. Test dans la tâche 5.
4. **Une photo illisible, ou une clé Mistral ou Groq absente.** Il faut une erreur 503 ou 502 avec un message en français, sans trace Python, et la saisie manuelle doit rester possible. Test dans la tâche 8.
5. **La validation d'un devis demandée alors que le contexte TVA est inconnu.** Elle doit être refusée avec une erreur 409. Test dans la tâche 5.

---

### Tâche 1 : tables Client, Affaire et Note, et seed des affaires à partir des notes

**Fichiers :**
- Modifier : `backend/app/models.py` (ajouter `Client`, `Affaire`, `Note`, et sur `Devis` les champs `affaire_id` et `notes_ids`)
- Créer : `backend/app/seed_affaires.py`
- Modifier : `backend/app/main.py` (appeler `seed_affaires` dans `lifespan` après `seed_referentiel`)
- Tests : `backend/tests/test_affaires.py`

**Interfaces :**
- Produit :
  - `Client(id, nom: str unique, type_client: str = "particulier", telephone: str = "", email: str = "")`.
  - `Affaire(id, client_id, titre, adresse = "", ville = "", phase = "contact", budget_ht: float | None, echeance: str = "", annee_construction: int | None, logement_plus_2ans: bool | None, local_pro: bool | None, etage: int | None, sans_ascenseur: bool | None, acces_difficile: bool | None, zone_abf: bool | None, depose_integrale: bool | None, cree_le: datetime)`. Les champs de contexte valent `None` quand ils sont inconnus.
  - `Note(id, affaire_id, origine: str, texte: Text, fichier: str | None, cree_le: datetime)`.
  - `Devis.affaire_id: int | None` et `Devis.notes_ids: str = "[]"` (liste JSON).
  - `PHASES: tuple[str, ...]` et `ORIGINES: tuple[str, ...]` dans `models.py`.
  - `seed_affaires(db: Session, dossier_notes: Path | None = None) -> int`. Elle renvoie le nombre d'affaires créées et ne fait rien si une affaire existe déjà. Le dossier par défaut est `chemin_referentiel().parent / "05-Notes-de-chantier"`, et il est ignoré s'il n'existe pas.
- Contenu du seed : une affaire par fichier `note_0X.txt`, en phase `visite`, avec une `Note` d'origine `fichier`. La ligne d'en-tête « [DONNÉES FICTIVES …] » est retirée. Les clients, titres et contextes sont fixés dans une table du module :

  | Fichier | Client (type) | Titre | Contexte connu |
  | :--- | :--- | :--- | :--- |
  | note_01 | Gaudin (particulier) | « Baie alu et fenêtre cuisine » | aucun (laissé à l'extraction) |
  | note_02 | Pasquier (particulier) | « 4 fenêtres PVC, appartement » | `etage = 3`, `sans_ascenseur = True`, `budget_ht = 6000` |
  | note_03 | SCI Tilleuls (sci) | « 6 logements, fenêtres alu et portes » | aucun |
  | note_04 | Rouxel (particulier) | « Porte d'entrée et volets bois » | aucun |

- [ ] **Étape 1 : écrire les tests qui échouent** dans `test_affaires.py` :
  - `test_seed_cree_quatre_affaires_avec_leur_note` : après `seed_affaires(db)`, on a 4 affaires. La note de Pasquier contient « SANS ascenseur » et ne contient pas « DONNÉES FICTIVES ».
  - `test_seed_idempotent` : un second appel renvoie 0.
  - `test_contexte_inconnu_par_defaut` : `Affaire(...).logement_plus_2ans is None` après création sans valeur.
  - `test_ajouter_colonnes_sur_devis_existant` : une base créée sans `affaire_id`, puis `ajouter_colonnes_manquantes`, contient la colonne.
- [ ] **Étape 2 : lancer les tests** et constater l'échec, avec une `ImportError` sur `seed_affaires`.
- [ ] **Étape 3 : écrire les modèles et `seed_affaires`.** Le fixture `db` de `conftest.py` ne seed que le référentiel : les tests appellent `seed_affaires` explicitement avec `Path(...)/data/05-Notes-de-chantier`. Ils sont `skipif` si le dossier `data/` est absent, comme dans `test_donnees_demo.py`.
- [ ] **Étape 4 : lancer toute la suite backend.** Résultat attendu : tout est vert.
- [ ] **Étape 5 : commit** `feat(affaires): tables client, affaire, note et seed depuis les notes de chantier`.

### Tâche 2 : routes clients, affaires et notes en texte

**Fichiers :**
- Créer : `backend/app/routes_affaires.py`
- Modifier : `backend/app/schemas.py`, et `backend/app/main.py` (`include_router(..., prefix="/api")`)
- Tests : `backend/tests/test_api_affaires.py`

**Interfaces :**
- Consomme : les modèles de la tâche 1.
- Produit (les champs de sortie reprennent ceux des modèles, plus des agrégats) :
  - `GET /api/affaires` renvoie `list[AffaireOut]`. `AffaireOut` contient `id, client_id, client_nom, titre, ville, phase, budget_ht, echeance, nb_notes, devis_numero: str | None, devis_statut: str | None`, plus les 9 champs de contexte.
  - `POST /api/affaires` (corps `AffaireIn`) renvoie 201 et `AffaireOut`. Le client est créé s'il n'existe pas, à partir de `client_nom` et `type_client`.
  - `GET /api/affaires/{id}` renvoie `AffaireDetailOut` : `AffaireOut`, plus `notes: list[NoteOut]` et `devis: list[DevisOut]`.
  - `PATCH /api/affaires/{id}/phase` (corps `{"phase": str}`) renvoie `AffaireOut`. Une phase hors `PHASES` donne une erreur 422.
  - `PATCH /api/affaires/{id}/contexte` (corps `ContexteIn`, les 9 champs facultatifs) renvoie `AffaireOut`. Seuls les champs envoyés sont mis à jour.
  - `GET /api/clients/{id}` renvoie `ClientDetailOut` : le client, plus `affaires: list[AffaireOut]`.
  - `POST /api/affaires/{id}/notes` (corps `{"texte": str (1..10000), "origine": "saisie" | "fichier" | "photo" | "vocal", "fichier": str | None}`) renvoie 201 et `NoteOut(id, affaire_id, origine, texte, fichier, cree_le)`.
  - `PUT /api/notes/{id}` (corps `{"texte"}`) et `DELETE /api/notes/{id}` (réponse 204).
  - Toute affaire, note ou client introuvable donne une erreur 404 avec le message « Affaire introuvable : {id} », et de même pour les autres.
- [ ] **Étape 1 : écrire les tests qui échouent.**
  - `test_creer_affaire_cree_le_client`
  - `test_changer_phase` (`devis_a_faire` est accepté, `gagne` donne une 422)
  - `test_ajouter_note_saisie`
  - `test_modifier_contexte_partiel` (envoyer `logement_plus_2ans` ne touche pas `etage`)
  - `test_detail_client_liste_ses_affaires`
  - `test_affaire_inconnue_404`
- [ ] **Étape 2 : lancer les tests.** Résultat attendu : ils échouent avec des 404 sur les routes absentes.
- [ ] **Étape 3 : écrire le routeur et les schémas.**
- [ ] **Étape 4 : lancer toute la suite backend.** Résultat attendu : vert.
- [ ] **Étape 5 : commit** `feat(affaires): routes clients, affaires, phases et notes`.

### Tâche 3 : pipeline et fiche client (front)

**Fichiers :**
- Créer : `frontend/src/api/affaires.ts`, `frontend/src/pages/Affaires.tsx`, `frontend/src/pages/ClientFiche.tsx`
- Modifier : `frontend/src/App.tsx` (routes `affaires`, `clients/:id`), `frontend/src/components/AppLayout.tsx` (lien « Affaires » en premier sous « Pilotage », icône `KanbanSquare`)
- Tests : `frontend/src/api/affaires.test.ts`, `frontend/e2e/affaires.spec.ts`

**Interfaces :**
- Consomme : les routes de la tâche 2.
- Produit (`frontend/src/api/affaires.ts`) :
  - les types `Phase`, `Affaire`, `AffaireDetail`, `Note`, `ClientDetail` ;
  - `PHASES: { code: Phase; label: string }[]`, avec les libellés « Premier contact », « Visite », « Devis à faire », « Devis envoyé », « Signé », « Perdu » ;
  - les fonctions `listerAffaires()`, `affaire(id)`, `creerAffaire(entree)`, `changerPhase(id, phase)`, `modifierContexte(id, champs)`, `client(id)`, `ajouterNote(id, texte, origine, fichier?)`, `modifierNote(id, texte)`, `supprimerNote(id)` ;
  - elles réutilisent `requete` et `ApiError` de `client.ts`. Les exporter si besoin.
- Écrans :
  - **`/affaires`** : six colonnes dans l'ordre de `PHASES`. Chaque carte montre le client (lien vers `/clients/:id`), le titre, le budget, le nombre de notes, le statut du devis, et une liste déroulante de phase qui appelle `changerPhase`. Un bouton « Nouvelle affaire » ouvre un petit formulaire (client, type, titre, ville).
  - **`/clients/:id`** : les coordonnées, puis une carte par affaire. Chaque carte affiche :
    - le contexte du chantier, chaque valeur inconnue étant affichée « à préciser » ;
    - les notes, en ordre chronologique, avec leur origine et l'option d'en modifier ou d'en supprimer une ;
    - la zone « Ajouter une note », avec quatre onglets : Saisie, Fichier texte, Photo, Vocal. Photo et Vocal restent désactivés jusqu'à la tâche 8 ;
    - les devis de l'affaire, avec un lien vers `/devis/:numero` ;
    - un bouton « Générer un devis », qui mène à `/affaires/:id/devis` (page de la tâche 6).
- [ ] **Étape 1 : écrire les tests qui échouent.**
  - Vitest : `PHASES` contient exactement les 6 codes de la conception, dans l'ordre.
  - Playwright (`affaires.spec.ts`) :
    - « le pipeline montre Pasquier en Visite et le déplace en Devis à faire » ;
    - « la fiche client permet d'ajouter une note saisie ».
- [ ] **Étape 2 : lancer `npm test`.** Résultat attendu : échec, car le module est introuvable.
- [ ] **Étape 3 : écrire le module API et les deux pages.**
- [ ] **Étape 4 : lancer `npm test`, `npm run build`, puis `docker compose up -d --build` et `npm run test:e2e`.** Résultat attendu : tout est vert, y compris `navigation.spec.ts`. Ajouter « Affaires » à la liste des liens de ce test.
- [ ] **Étape 5 : commit** `feat(front): pipeline des affaires et fiche client`.

### Tâche 4 : extraction des notes (LLM injecté et repli sans LLM)

**Fichiers :**
- Créer : `backend/app/copilote/alias.py` (`ALIAS_PRODUITS`, recopié tel quel de la branche de Daryl : `git show origin/feature/integration-llm-huggingface:backend/app/graph/ontologie.py`)
- Créer : `backend/app/copilote/extraction_notes.py`
- Tests : `backend/tests/test_extraction_notes.py`

**Interfaces :**
- Produit :
  - `class LigneExtraite(BaseModel)` : `ref: str`, `quantite: int`, `justification: str` (phrase de la note), `doute: str | None = None`.
  - `class FaitExtrait(BaseModel)` : `valeur: bool | None`, `justification: str = ""`.
  - `class ExtractionLLM(BaseModel)` : `lignes: list[LigneExtraite]`, `logement_plus_2ans: FaitExtrait`, `local_pro: FaitExtrait`, `sans_ascenseur: FaitExtrait`, `acces_difficile: FaitExtrait`, `zone_abf: FaitExtrait`, `depose_integrale: FaitExtrait`, `etage: int | None`, `a_chiffrer_plus_tard: list[str]`, `questions: list[str]`. Chaque champ porte une `description=` qui sert de consigne au modèle.
  - `class Extraction(BaseModel)` : les mêmes champs, après contrôle, plus `methode: Literal["llm", "secours"]`.
  - `Appelant = Callable[[str], ExtractionLLM]`.
  - `appelant_depuis_chat(chat: BaseChatModel) -> Appelant` renvoie `chat.with_structured_output(ExtractionLLM).invoke`.
  - `extraire(notes: list[str], catalogue: list[dict], appeler: Appelant | None) -> Extraction`. `catalogue` contient des éléments `{"ref", "designation", "categorie"}`. Le prompt contient les notes, le catalogue et la consigne « n'invente aucune référence ; si une information manque, mets valeur null et pose une question ».
  - **Contrôles après l'appel du LLM** :
    - normaliser chaque `ref` via `ALIAS_PRODUITS` (sans tenir compte de la casse ni des espaces) ;
    - écarter toute référence hors catalogue ou de quantité inférieure ou égale à 0, en ajoutant la question « Produit non reconnu : « {justification} ». Quelle référence ? » ;
    - si `logement_plus_2ans.valeur` ou `local_pro.valeur` vaut `None`, ajouter une question fixe. Ces textes sont exacts : « Le logement a-t-il plus de 2 ans ? » et « S'agit-il d'un local professionnel ? ».
  - **Repli** quand `appeler` est `None` ou lève une exception :
    - repérer les alias de `ALIAS_PRODUITS` présents dans le texte, avec une quantité égale au nombre qui précède immédiatement l'alias (1 par défaut) ;
    - tout le contexte reste `None` ;
    - `methode = "secours"`.
- [ ] **Étape 1 : écrire les tests qui échouent**, avec un `appeler` factice qui renvoie un `ExtractionLLM` fixé.
  - `test_reference_inventee_devient_question` : la référence « FEN-MAGIQUE-99 » est écartée, et une question contient « Produit non reconnu ».
  - `test_alias_normalise` : « fen pvc 2v » donne `PVC-FEN-CONF-04`.
  - `test_logement_inconnu_ajoute_la_question` : `"Le logement a-t-il plus de 2 ans ?" in e.questions`.
  - `test_quantite_nulle_ecartee`.
  - `test_secours_si_llm_en_erreur` : un `appeler` qui lève `RuntimeError` donne `methode == "secours"`. Pour la note 02, on obtient une ligne `PVC-FEN-CONF-04` de quantité 4.
  - `test_secours_sans_produit_renvoie_zero_ligne` : le texte « rappeler le client » donne `lignes == []` et au moins une question.
- [ ] **Étape 2 : lancer les tests.** Résultat attendu : échec, car le module est introuvable.
- [ ] **Étape 3 : écrire `alias.py` et `extraction_notes.py`.**
- [ ] **Étape 4 : lancer toute la suite backend.** Résultat attendu : vert.
- [ ] **Étape 5 : commit** `feat(copilote): extraction structurée des notes avec contrôles et repli`.

### Tâche 5 : brouillon de devis et validation rattachée à l'affaire

**Fichiers :**
- Créer : `backend/app/devis_assiste.py`
- Modifier : `backend/app/routes_affaires.py` et `backend/app/schemas.py`
- Tests : `backend/tests/test_devis_assiste.py`

**Interfaces :**
- Consomme :
  - `extraire`, `appelant_depuis_chat` et `Extraction` (tâche 4) ;
  - `routes._calculer` et `routes._appliquer_chiffrage` ;
  - `routes_copilote.get_chat` comme dépendance, surchargée dans les tests.
- Produit :
  - `construire_brouillon(db, affaire: Affaire, notes_ids: list[int], complement: str, appeler: Appelant | None, jour: date) -> BrouillonOut`.
  - `BrouillonOut` contient :
    - `extraction: Extraction` ;
    - `contexte` : le contexte final, c'est-à-dire celui de l'affaire, qui l'emporte, complété par l'extraction ;
    - `pre_devis_in: PreDevisIn | None` ;
    - `chiffrage: PreDevisOut | None` ;
    - `tva_bloquee: bool` ;
    - `questions: list[str]` ;
    - `sources: list[str]` : les références catalogue (`source_catalogue`), les codes de règles et « Note #{id} ({origine}) ».
  - Les majorations de chantier se déduisent du contexte, avec ce tableau :

    | Contexte | Code de majoration |
    | :--- | :--- |
    | (`sans_ascenseur` vrai et `etage` ≥ 2) ou `acces_difficile` vrai | `MAJ-CHNT-ACCES-08` (+15 %) |
    | `zone_abf` vrai | `MAJ-CHNT-CENTRE-09` (+10 %) |
    | `depose_integrale` vrai | `MAJ-CHNT-DEPOSE-07` (+25 %) |

    Ces codes ont été vérifiés dans le référentiel le 16 décembre 2026, avec `GET /api/regles`.
  - Si `tva_bloquee` est vrai (âge du logement ou usage professionnel inconnu), on appelle `_calculer` avec `logement_plus_2ans=False, local_pro=False` pour obtenir les montants hors taxes. Ensuite :
    - dans chaque ligne de `chiffrage`, `taux_tva` passe à 0 et `code_regle_tva` à « À CONFIRMER » ;
    - `tva` devient `[]` et `total_ttc` passe à `total_ht`.

    Le front n'affiche alors ni TVA ni TTC (voir la tâche 6).
  - Sans aucune ligne extraite, `pre_devis_in` et `chiffrage` valent `None`, et le moteur n'est pas appelé.
  - `POST /api/affaires/{id}/brouillon-devis` reçoit `{"notes_ids": list[int], "complement": str = "", "reponses": ContexteIn | None}` et renvoie `BrouillonOut`. Les `reponses` sont d'abord enregistrées dans l'affaire (comme `PATCH /contexte`). Les notes qui n'appartiennent pas à l'affaire donnent une erreur 422.
  - `POST /api/affaires/{id}/devis` reçoit `{"pre_devis": PreDevisIn, "notes_ids": list[int], "objet": str}` et renvoie 201 et `DevisOut`. Son comportement :
    - erreur 409 « Contexte TVA incomplet : répondez aux questions avant de valider. » si `affaire.logement_plus_2ans` ou `affaire.local_pro` vaut `None` ;
    - sinon, création via `_appliquer_chiffrage`, avec le client et la ville de l'affaire ;
    - `affaire_id`, `notes_ids` et `valide_par_bruno = True` sont renseignés, puis l'affaire passe en `devis_envoye`.
- [ ] **Étape 1 : écrire les tests qui échouent.** `get_chat` est surchargé par un objet dont `with_structured_output(...).invoke` renvoie un `ExtractionLLM` fixé.
  - `test_brouillon_pasquier_bloque_la_tva_et_pose_la_question` : il y a des montants HT, `tva_bloquee` est vrai, et la question sur l'âge du logement est présente.
  - `test_reponse_enregistree_et_prioritaire` : on répond `logement_plus_2ans=True`, puis on régénère avec un LLM qui renvoie `False`. Le contexte final vaut `True`, et l'affaire est enregistrée à `True`.
  - `test_montants_viennent_du_moteur` : le `total_ht` du brouillon est égal à celui de `POST /api/pre-devis/calculer` avec le même `pre_devis_in`.
  - `test_sans_ligne_pas_d_appel_moteur` : `chiffrage is None` et le statut est 200.
  - `test_validation_refusee_si_contexte_inconnu` : statut 409.
  - `test_validation_rattache_le_devis_et_avance_la_phase`.
  - `test_note_d_une_autre_affaire_refusee` : statut 422.
- [ ] **Étape 2 : lancer les tests.** Résultat attendu : échec avec des 404.
- [ ] **Étape 3 : écrire `devis_assiste.py` et les deux routes.** Les exceptions LLM (`groq.RateLimitError`, `httpx.ConnectError`, etc.) ne doivent pas remonter : on passe à `appeler=None` (repli) et on ajoute une alerte dans `extraction.questions` : « Copilote indisponible : extraction simplifiée, vérifiez chaque ligne. »
- [ ] **Étape 4 : lancer toute la suite backend.** Résultat attendu : vert.
- [ ] **Étape 5 : commit** `feat(devis): brouillon de devis depuis les notes, chiffré par le moteur`.

### Tâche 6 : écran de revue et PDF

**Fichiers :**
- Créer : `frontend/src/pages/DevisRevue.tsx` (route `affaires/:id/devis`)
- Modifier : `frontend/src/api/affaires.ts` (`genererBrouillon`, `validerDevisAffaire`), `frontend/src/App.tsx`, `frontend/src/pages/DevisDocument.tsx` (si `?imprimer=1`, appeler `window.print()` une fois les données chargées)
- Tests : `frontend/e2e/devis-assiste.spec.ts`

**Interfaces :**
- Consomme : les routes de la tâche 5.
- Produit :
  - `genererBrouillon(id, notesIds, complement, reponses?) -> Promise<Brouillon>` ;
  - `validerDevisAffaire(id, preDevis, notesIds, objet) -> Promise<{ numero: string }>`.
- Écran :
  - **Colonne gauche** : les notes de l'affaire, avec une case à cocher chacune (toutes cochées par défaut), une zone « Complément », et le bouton « Générer le devis ».
  - **Colonne principale** :
    - le contexte du chantier, chaque valeur avec sa justification en petit ;
    - un bloc « Questions » : un oui/non par question de contexte connue, puis « Recalculer », qui envoie les `reponses` ;
    - « À chiffrer plus tard », en liste ;
    - le tableau des lignes : désignation, quantité, PU, fourniture, pose, TVA (« à confirmer » si `tva_bloquee`), règle, justification, et une case « Vérifié » ;
    - les totaux (le TTC est masqué si `tva_bloquee`), les mentions obligatoires, puis les sources, en bas.
  - **Bouton « Valider et générer le PDF »** :
    - il n'est actif que si toutes les cases « Vérifié » sont cochées, s'il n'y a plus de question, et si `tva_bloquee` est faux ;
    - il appelle `validerDevisAffaire`, puis ouvre `/devis/{numero}?imprimer=1`.
  - **Chaque régénération décoche toutes les cases.**
  - Si `extraction.methode === "secours"`, un bandeau d'avertissement s'affiche.
- [ ] **Étape 1 : écrire le test e2e qui échoue**, « Pasquier : générer, répondre aux questions, tout vérifier, valider ».
  - Le bouton de validation est désactivé avant les réponses.
  - Après avoir répondu « oui » au logement de plus de 2 ans et « non » au local professionnel, puis « Recalculer », le TTC apparaît.
  - Une fois les cases cochées, le bouton s'active, et la validation mène à `/devis/` suivi du numéro.
  - Le e2e tourne sans LLM joignable : le repli suffit, et l'affichage du bandeau est vérifié.
- [ ] **Étape 2 : lancer `npm run test:e2e -- devis-assiste`.** Résultat attendu : échec, la route est absente.
- [ ] **Étape 3 : écrire la page et les deux fonctions d'API.**
- [ ] **Étape 4 : lancer `npm test`, `npm run build` et `npm run test:e2e`.** Résultat attendu : vert.
- [ ] **Étape 5 : commit** `feat(front): revue du devis assisté, validation et impression PDF`.

### Tâche 7 : discussion avec le copilote dans la revue

**Fichiers :**
- Créer : `frontend/src/components/CopiloteDevis.tsx`
- Modifier : `frontend/src/pages/DevisRevue.tsx`, et `frontend/src/api/client.ts` si `questionCopilote` n'accepte pas encore d'historique
- Tests : `frontend/src/components/CopiloteDevis.test.ts` (fonction pure)

**Interfaces :**
- Consomme : `POST /api/copilote/question`, avec le corps `{question, historique: {role, content}[]}` (au plus 20 messages, 4 000 caractères chacun).
- Produit : `contexteDevis(b: Brouillon): string`. Ce résumé d'au plus 4 000 caractères liste le contexte du chantier, les lignes (référence, quantité, règle TVA) et les questions ouvertes. Il est envoyé comme premier message `user` de l'historique, préfixé par « Devis en cours de revue : ».
- Panneau latéral :
  - fil de discussion, avec les sources et les alertes de chaque réponse, comme sur la page Copilote ;
  - sous chaque message de Bruno, un bouton « Ajouter au devis », qui ajoute le texte au complément et relance `genererBrouillon`.
- [ ] **Étape 1 : écrire les tests qui échouent.**
  - `contexteDevis` tronque à 4 000 caractères ;
  - il contient « À CONFIRMER » quand `tva_bloquee` est vrai ;
  - il liste chaque référence.
- [ ] **Étape 2 : lancer `npm test`.** Résultat attendu : échec.
- [ ] **Étape 3 : écrire le composant et la fonction.**
- [ ] **Étape 4 : lancer `npm test` et `npm run build`, puis faire un essai à la main sur Ollama.** Question : « pourquoi cette TVA ? ». La réponse doit citer une règle avec ses sources.
- [ ] **Étape 5 : commit** `feat(front): discussion avec le copilote pendant la revue du devis`.

### Tâche 8 : notes par photo (Mistral OCR) et par la voix (Whisper sur Groq)

**Fichiers :**
- Créer : `backend/app/services/__init__.py`, `backend/app/services/ocr.py`, `backend/app/services/transcription.py`
- Modifier :
  - `backend/app/routes_affaires.py` ;
  - `backend/requirements.txt` (ajout de `mistralai>=1.0`, et `groq>=0.11` explicitement) ;
  - `docker-compose.yml` (transmettre `MISTRAL_API_KEY: ${MISTRAL_API_KEY:-}` au backend) ;
  - `.env.example` (ajouter `MISTRAL_API_KEY=`) ;
  - `frontend/src/pages/ClientFiche.tsx` (activer les onglets Photo et Vocal).
- Tests : `backend/tests/test_notes_medias.py`

**Interfaces :**
- Produit :
  - `class ServiceIndisponible(RuntimeError)`, avec un message en français.
  - `lire_image(contenu: bytes, mime: str) -> str` : appel `mistral-ocr-latest` avec une image en data-URL base64, qui renvoie le markdown des pages concaténé. Sans clé : `ServiceIndisponible("OCR non configuré : ajoutez MISTRAL_API_KEY.")`.
  - `transcrire(contenu: bytes, nom: str) -> str` : appel Groq `audio.transcriptions.create(model="whisper-large-v3-turbo", language="fr")`. Sans clé : `ServiceIndisponible("Transcription non configurée : ajoutez GROQ_API_KEY.")`.
  - `POST /api/affaires/{id}/notes/photo` (envoi de fichier, jpg, png ou webp, au plus 10 Mo) et `POST /api/affaires/{id}/notes/vocal` (webm, m4a, mp3 ou wav, au plus 25 Mo) :
    - ils renvoient `{"texte": str, "fichier": str}` et **n'enregistrent pas la note** ;
    - le fichier d'origine est conservé dans `/app/data/uploads/` ;
    - `ServiceIndisponible` donne une erreur 503 avec son message, et toute autre erreur du fournisseur donne une erreur 502 « Le service a renvoyé une erreur. » ;
    - un format refusé donne une erreur 415.
  - Le front affiche le texte dans une zone modifiable. « Enregistrer » appelle `ajouterNote(id, texte, "photo" | "vocal", fichier)`.
  - Le vocal s'enregistre avec `MediaRecorder` (`audio/webm`), avec un bouton qui bascule entre « Enregistrer » et « Arrêter ».
- [ ] **Étape 1 : écrire les tests qui échouent**, en remplaçant (monkeypatch) `lire_image` et `transcrire` dans `routes_affaires`.
  - `test_photo_renvoie_le_texte_sans_creer_de_note`
  - `test_photo_sans_cle_503_message_fr`
  - `test_format_refuse_415`
  - `test_vocal_renvoie_la_transcription`
- [ ] **Étape 2 : lancer les tests.** Résultat attendu : échec.
- [ ] **Étape 3 : écrire les services, les routes et le front.** Puis lancer `docker compose build backend`.
- [ ] **Étape 4 : lancer la suite backend, `npm run build`, puis faire un essai réel.** Avec `scan_DOC_20260156.jpg`, du texte doit être lu. Un enregistrement de 5 secondes doit être transcrit.
- [ ] **Étape 5 : commit** `feat(notes): ajout de notes par photo (OCR) et par la voix (transcription)`.

### Tâche 9 : factures fournisseurs, comptabilité et planning (backend repris de Daryl)

**Fichiers :**
- Modifier : `backend/app/models.py`. Recopier de `origin/feature/integration-llm-huggingface` les modèles `FactureFournisseur`, `FactureLigne`, `MouvementComptable` et `PlanningPose`, en retirant leurs relations vers `Chantier` et `NoteChantier`. `PlanningPose.devis_id` est conservé.
- Créer : `backend/app/services/ingestion.py`. Ne reprendre de Daryl que :
  - `parser_csv_compta` et `importer_csv_compta`, ainsi que leurs fonctions auxiliaires ;
  - `_seed_planning_poses` ;
  - une fonction `seed_metier(db, dossier_data) -> dict` qui charge l'export comptable et le planning, et ne fait rien si les données existent déjà.
- Créer : `backend/app/routes_metier.py`. Ne reprendre de Daryl que les routes `comptabilite/synthese`, `comptabilite/import-csv`, `factures-fournisseurs` (liste et détail) et `crm/planning`. Le scan est réécrit, voir ci-dessous.
- Créer : `backend/app/services/factures.py`, qui contient `extraire_facture(texte_ocr: str, catalogue, appeler) -> FactureExtraite`. C'est une sortie structurée du LLM : fournisseur, numéro, date, lignes (référence brute, désignation, quantité, PU HT), total HT, TVA, TTC et mention manuscrite. Les références sont normalisées par `ALIAS_PRODUITS`. Le contrôle « calcul juste » et l'écart avec l'accord se calculent en Python, à partir de la fonction `_verifier_calcul_facture` de Daryl.
- Route `POST /api/factures-fournisseurs/scanner` : elle enchaîne `lire_image` (tâche 8), puis `extraire_facture`, puis l'enregistrement. Une facture dont le numéro existe déjà est mise à jour, pas dupliquée.
- Modifier : `backend/app/main.py` (routeur et `seed_metier`).
- Tests : `backend/tests/test_metier.py`. Reprendre ceux de Daryl qui portent sur le CSV et le planning. Ajouter :
  - `test_scan_facture_calcul_juste` (avec un faux OCR et un faux LLM) ;
  - `test_scan_meme_numero_met_a_jour` ;
  - `test_synthese_compta_apres_seed`.

**Interfaces produites :** les réponses JSON des routes de Daryl, conservées telles quelles. La tâche 10 lit leur forme dans `routes_metier.py`.

- [ ] **Étape 1 : recopier les tests de Daryl** (`git show origin/feature/integration-llm-huggingface:backend/tests/test_metier.py`), garder ceux qui portent sur le CSV et le planning, puis écrire les trois nouveaux tests.
- [ ] **Étape 2 : lancer les tests.** Résultat attendu : échec.
- [ ] **Étape 3 : recopier et adapter les modèles, l'ingestion et les routes, puis écrire `factures.py`.** Toute référence à `FACTURES_SCANS_CONNUS`, à `_rechercher_scan_connu` ou à `HF_TOKEN` doit disparaître. Vérifier avec `grep -rn "SCANS_CONNUS\|HF_TOKEN" backend/app`, qui ne doit rien renvoyer.
- [ ] **Étape 4 : lancer toute la suite backend.** Résultat attendu : vert.
- [ ] **Étape 5 : commit** `feat(metier): factures fournisseurs scannées, comptabilité et planning des poses`.

### Tâche 10 : pages métier, tableau de bord réel et retrait de la démonstration

**Fichiers :**
- Modifier :
  - `frontend/src/pages/Comptabilite.tsx`, réécrit sur `comptabilite/synthese` et `import-csv`, en reprenant la logique de la version de Daryl et le balisage de la charte ;
  - `frontend/src/pages/Dashboard.tsx` : nombre d'affaires par phase, devis à relancer (`GET /api/devis`), alertes ;
  - `frontend/src/components/AppLayout.tsx`, dont les liens deviennent, dans cet ordre : Affaires, Tableau de bord, Devis, Factures fournisseurs, Comptabilité, Planning des poses, Question au référentiel, Référentiel & partenaires, Alertes & brief ;
  - `frontend/src/App.tsx`.
- Créer :
  - `frontend/src/pages/Factures.tsx` : la liste, le détail (lignes, écart, « calcul juste »), et un bouton « Scanner une facture », qui envoie le fichier et affiche le résultat ;
  - `frontend/src/pages/Planning.tsx` : un tableau par semaine, avec les heures prévues et réelles ;
  - `frontend/src/api/metier.ts`.
- Supprimer : `frontend/src/pages/PreDevis.tsx`, la route `pre-devis/note-01`, et dans `demo.ts`/`demo.json` les exports `devis`, `kpi`, `notes`, `pipeline`, `compta` et `factures`.
  - On garde `AUJOURDHUI`, qui est utilisé par 15 fichiers.
  - `PreDevisListe` et `PreDevisEditeur` restent, sous le libellé « Devis ». L'éditeur est accessible par un lien secondaire « Saisie manuelle ».
- Tests : adapter `frontend/e2e/navigation.spec.ts` aux nouveaux liens. Ajouter `frontend/e2e/metier.spec.ts` :
  - « la comptabilité affiche la synthèse chargée » ;
  - « le planning affiche des poses ».
- [ ] **Étape 1 : écrire et adapter les e2e** (ils échouent).
- [ ] **Étape 2 : lancer `npm run test:e2e`.** Résultat attendu : échec sur les nouvelles pages.
- [ ] **Étape 3 : écrire les pages et les modules API, puis retirer la démonstration.** Vérifier avec `grep -rn "from '../data/demo'" frontend/src | grep -v AUJOURDHUI`, qui ne doit rien renvoyer.
- [ ] **Étape 4 : lancer `npm test`, `npm run build`, `npm run lint` et `npm run test:e2e`, puis la suite backend.** Résultat attendu : tout est vert.
- [ ] **Étape 5 : commit** `feat(front): pages factures, comptabilité et planning branchées sur l'API, sans données de démo`.

### Tâche 11 : répétition générale sur Groq

**Fichiers :**
- Créer : `docs/demo/scenario-video.md`, le déroulé minuté des 10 minutes :
  - 0:00 à 1:00 : pipeline ;
  - 1:00 à 2:00 : fiche Pasquier ;
  - 2:00 à 3:00 : note photo et note vocale ;
  - 3:00 à 6:00 : génération, questions, revue et discussion ;
  - 6:00 à 7:00 : validation et PDF ;
  - 7:00 à 8:30 : scan d'une facture, comptabilité, planning ;
  - 8:30 à 10:00 : graphe dans Neo4j Browser et garde-fous.

  Les clics exacts et les phrases à dire figurent pour chaque étape.

- [ ] **Étape 1 : préparer la pile.** Passer `LLM_FOURNISSEUR=groq` dans `.env`, puis lancer `docker compose up -d --build backend` (`restart` ne suffit pas, à cause du `lru_cache`). Réinitialiser la base de démonstration avec `docker compose down` puis `docker volume rm copilote-ateliers-michel_backend-data` et `docker compose up -d`, **après accord de l'utilisateur**.
- [ ] **Étape 2 : dérouler le scénario de bout en bout, une fois, en comptant les requêtes Groq.** Il faut rester sous 30 requêtes, pour garder de quoi faire deux prises.
- [ ] **Étape 3 : corriger ce qui casse.** Chaque correction suit le cycle test, puis code, puis commit.
- [ ] **Étape 4 : commit** `docs(demo): scénario de la vidéo de démonstration`.
