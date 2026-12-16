# Parcours « affaire → notes → devis assisté → PDF » et modules métier

Date : 16 décembre 2026. Échéance : vidéo de démonstration de 10 minutes, à rendre au plus tard le vendredi 18 décembre 2026 à 23 h 59.

## Intention

Bruno ne doit plus fabriquer ses devis à la main. Aujourd'hui, l'éditeur de pré-devis lui fait choisir chaque référence, chaque quantité, chaque majoration et chaque contexte de logement. Le calcul est déjà fait par le backend, mais toute la saisie reste manuelle.

Avec la nouvelle version :

1. Bruno suit ses affaires dans un pipeline, comme dans un CRM.
2. Il ajoute ses notes à la fiche de l'affaire : saisie, import de texte, photo ou voix.
3. Le copilote transforme ces notes en devis chiffré par le graphe et le moteur, avec ses sources.
4. Bruno vérifie chaque élément. Il peut discuter avec le copilote pour comprendre un chiffre ou lui donner une information oubliée.
5. Quand tout est validé, Bruno génère le PDF.

Les factures fournisseurs, la comptabilité et le planning des poses doivent aussi figurer dans l'application. Ils sont repris du travail de Daryl (branche `feature/integration-llm-huggingface`).

## Objectifs

- **Un parcours complet et réel, filmable en continu.** Il part d'une affaire avec une note, passe par la génération, la revue, la discussion et la validation, et se termine par le PDF. Aucune donnée de démonstration figée n'est utilisée.
- **Un pipeline des affaires** en colonnes par phase, avec changement de phase.
- **Une fiche client** qui regroupe ses affaires, leurs notes et leurs devis.
- **Quatre façons d'ajouter des notes** : saisie, fichier texte, photo (OCR), voix (transcription).
- **Les modules factures fournisseurs, comptabilité et planning**, branchés sur la base.
- **Le retrait des pages de démonstration** qui lisent `frontend/src/data/demo.ts`.

## Ce qui n'est pas visé

- La saisie et la modification du référentiel (produits, fournisseurs, accords) depuis l'interface. Ce sujet a été discuté et reporté à après la démo.
- L'authentification.
- La génération du PDF côté serveur. On garde l'impression du navigateur depuis la page de document existante (« Enregistrer en PDF »).
- La qualité « production » des modules repris de Daryl.

## Ce qui ferait échouer le projet, même si tout fonctionne

- **Le LLM décide d'un taux de TVA ou d'un prix.** C'est interdit. Le LLM ne fait qu'extraire des données structurées. Les prix et la TVA viennent du moteur et du graphe.
- **Une information manque et le système la devine.** Exemple : l'âge du logement dans la note 2. Le système doit la signaler comme une question à Bruno.
- **La reconnaissance d'une facture « d'après le nom du fichier ».** Cette solution de secours de Daryl ne fonctionne qu'en démo. Elle n'est pas reprise.
- **Une vidéo impossible à tourner** parce que le quota Groq est épuisé, ou parce qu'un service est en panne.

## Contraintes

- La branche part de `main` (9027f57). La branche de Daryl n'est pas fusionnée : on en recopie des morceaux.
- Les garde-fous du copilote (`agent.py`, `verifier`, `RAPPEL_TVA`) et le moteur `engine/tva.py` restent tels quels. Les modifications de Daryl sur ces fichiers ne sont pas reprises.
- La charte graphique vient de la PR #37 (`AppLayout`, composants existants). Les pages de Daryl ont été écrites avant cette charte : on reprend leur logique, pas leur balisage.
- Quota Groq gratuit : 100 requêtes par jour et 8 000 jetons par minute. Le développement se fait sur Ollama (`qwen3:8b`) et la vidéo se tourne sur Groq.
- Les clés disponibles dans `.env` sont `GROQ_API_KEY` et `MISTRAL_API_KEY`. Aucune clé n'est affichée ni commitée.
- Les données sont dans `data/`, notamment les notes de chantier 01 à 04, les scans de factures, l'export comptable et le planning des poses.

## Approches envisagées

| | Approche | Ce qu'elle coûte | Décision |
| :--- | :--- | :--- | :--- |
| A | Tout reconstruire proprement depuis `main` | Irréaliste d'ici vendredi : on aurait un logiciel à moitié fini et pas de vidéo | Écartée |
| B | Construire le parcours principal, faire un pipeline simple, reprendre de Daryl les factures, la comptabilité et le planning | Les modules repris restent au niveau de qualité de Daryl | **Retenue par l'utilisateur** |
| C | Fusionner toute la branche de Daryl, puis l'adapter | Conflits sur `agent.py` et `tva.py`, et ses changements cassent les garde-fous de TVA | Écartée |

## Décisions prises avec l'utilisateur

- On part de `main` et on reprend des morceaux de Daryl (approche B).
- Les factures fournisseurs, la comptabilité et le planning font partie de l'application.
- Pour la photo, on utilise Mistral OCR (la bibliothèque `mistralai` est déjà installée). On ne passe au modèle vision de Groq que si l'écriture n'est pas lue correctement.

## Conception

### Données (SQLite, SQLAlchemy)

Les tables `Client`, `Chantier` et `NoteChantier` sont reprises de Daryl, avec ces ajustements :

- **`Client`** : nom, type (particulier, SCI, collectivité, professionnel), téléphone, email.
- **`Affaire`** : c'est le `Chantier` de Daryl, augmenté d'une phase.
  - Champs : client, titre, adresse, ville, phase, budget (facultatif), échéance souhaitée (texte libre).
  - Contexte du chantier : année de construction, local professionnel, étage, sans ascenseur, accès difficile, zone ABF.
  - **Chaque champ de contexte peut rester vide**, ce qui veut dire « inconnu ». C'est indispensable pour poser une question au lieu de deviner.
  - Phases : `contact` → `visite` → `devis_a_faire` → `devis_envoye` → `signe` → `perdu`.
- **`Note`** : affaire, origine (`saisie`, `fichier`, `photo`, `vocal`), texte, chemin de l'image ou de l'audio d'origine, date.
- **`Devis`** (table existante), avec deux ajouts :
  - le lien vers l'affaire ;
  - la liste des notes utilisées, sous forme de liste JSON d'identifiants.
- **Factures fournisseurs, lignes de facture, mouvements comptables, poses** : tables reprises de Daryl, sans modification de structure.
- **Remplissage initial de la base** (seed) :
  - les clients et affaires des notes 01 à 04, chacune avec sa note ;
  - l'export comptable, le planning et les devis anciens, avec la reprise des fonctions d'import de Daryl (`services/ingestion.py`) ;
  - le seed reste idempotent.

### Ajout de notes

- **`POST /api/affaires/{id}/notes`** : texte saisi ou fichier texte.
- **`POST /api/affaires/{id}/notes/photo`** :
  - l'image est envoyée à Mistral OCR ;
  - le texte reconnu est **renvoyé à Bruno pour relecture avant l'enregistrement de la note** ;
  - l'image est conservée dans `/app/data/uploads`.
- **`POST /api/affaires/{id}/notes/vocal`** :
  - l'audio est transcrit avec Whisper (`whisper-large-v3-turbo`) sur Groq ;
  - le texte transcrit est aussi relu par Bruno avant l'enregistrement.
- **Côté front** :
  - l'enregistrement vocal utilise `MediaRecorder`, et la photo un champ de fichier avec `capture` ;
  - dans les deux cas, le texte s'affiche dans une zone modifiable avant l'enregistrement.

### Génération du devis : le LLM extrait, le moteur calcule

**`POST /api/affaires/{id}/brouillon-devis`**, avec les identifiants des notes retenues et un texte complémentaire facultatif.

1. **Extraction par le LLM.**
   - Le LLM reçoit trois entrées : le texte des notes, le contexte déjà connu de l'affaire, et le catalogue compact (référence, désignation, catégorie).
   - Il produit une sortie structurée (pydantic, `with_structured_output`) :
     - `lignes` : référence, quantité, phrase de la note qui la justifie, et éventuel doute ;
     - `contexte` : logement de plus de 2 ans, local professionnel, étage, sans ascenseur, accès difficile, zone ABF. Chaque valeur vaut vrai, faux ou inconnu, accompagnée de la phrase qui la justifie ;
     - `a_chiffrer_plus_tard` : par exemple « cuisine, on verra plus tard » ;
     - `questions` : ce qu'il faut demander à Bruno.
2. **Contrôles automatiques.**
   - Les appellations courantes sont traduites en références grâce à la table de correspondance de Daryl (`ALIAS_PRODUITS`), qui est copiée dans un module à part, sans toucher à `ontologie.py`.
   - Toute référence absente du catalogue est refusée et transformée en question.
   - Le contexte connu de l'affaire l'emporte sur l'extraction.
   - Si l'âge du logement ou l'usage professionnel reste inconnu, **le moteur ne calcule pas la TVA** et une question est posée.
3. **Calcul.**
   - Le moteur existant (`engine/pricing.py`, l'équivalent de `/pre-devis/calculer`) calcule les prix, les majorations et la TVA par règle.
   - Il produit déjà le détail par ligne : le code de règle TVA, son explication et la source catalogue.
4. **Réponse.**
   - Elle contient le pré-devis calculé et, pour chaque élément, la phrase de la note qui le justifie et sa source (catalogue ou règle).
   - Elle contient aussi les questions ouvertes et les éléments à chiffrer plus tard.
   - Si une question bloque la TVA, la réponse contient les lignes sans TVA, et le statut `incomplet`.

Si le LLM ne répond pas, une solution de secours sans LLM prend le relais. Elle est reprise du principe de Daryl : correspondance des appellations et quantités repérées dans le texte. Elle sert à ce que la démo ne casse pas.

### L'écran de revue

Page `/affaires/:id/devis`.

**Colonne de gauche : les notes.**
- Les notes de l'affaire, avec des cases pour choisir celles à utiliser.
- Une zone de complément.
- Le bouton « Générer le devis ».

**Colonne principale : le devis proposé.**
- **Le contexte du chantier**, chaque valeur affichée avec sa phrase justificative.
- **Les questions ouvertes.** Bruno y répond, puis relance le calcul.
- **Les lignes du devis.** Chacune montre la désignation, la quantité, le prix, la pose, la TVA, la règle appliquée et la phrase de la note qui la justifie. Une case « vérifié » est cochée par Bruno.
- **Les totaux et les mentions obligatoires.**
- **Les sources**, en bas : références du catalogue, codes de règles, notes utilisées.

**Panneau de discussion : le copilote existant (`/copilote/question`).**
- Le pré-devis courant lui est transmis comme contexte de la conversation.
- Il peut expliquer un chiffre en appelant le graphe.
- Si Bruno donne une information nouvelle, elle est ajoutée au complément et le devis est régénéré. Tous les éléments déjà cochés sont alors décochés.

**Le bouton « Valider et générer le PDF ».**
- Il n'est actif que lorsque toutes les lignes sont vérifiées et qu'aucune question n'est ouverte.
- Il enregistre le devis (avec `api.creerDevis` et `validerDevis` existants), le rattache à l'affaire, fait passer l'affaire en `devis_envoye`, puis ouvre `/devis/:numero` (la page `DevisDocument`) avec l'impression lancée.

### Pipeline et fiche client

- **`/affaires`** :
  - colonnes par phase, une carte par affaire (client, titre, budget, nombre de notes, statut du devis) ;
  - changement de phase par une liste déroulante sur la carte. Le glisser-déposer n'est pas indispensable ;
  - bouton « Nouvelle affaire ».
- **`/clients/:id`** :
  - coordonnées du client ;
  - ses affaires, avec pour chacune ses notes (ajout par les quatre moyens) et ses devis ;
  - bouton « Générer un devis ».
- **Les routes correspondantes** : CRUD minimal pour `clients` et `affaires`, `PATCH /affaires/{id}/phase`, et lecture des notes et devis d'une affaire.

### Modules repris de Daryl

- **Factures fournisseurs.**
  - Liste et détail : lignes, écart avec l'accord fournisseur, calcul juste ou faux.
  - « Scanner une facture » passe par **le même service OCR que les notes** (Mistral OCR), puis par une extraction structurée par le LLM.
  - Sa solution de secours d'après le nom de fichier est supprimée. Les factures des scans de `data/` sont chargées au seed, à partir de son code d'import.
- **Comptabilité.** Synthèse et import CSV, avec ses routes `comptabilite/synthese` et `import-csv`. La page `Comptabilite.tsx` est réécrite sur l'API, dans la charte.
- **Planning des poses.** Route `crm/planning`. Une page simple : une table par semaine, avec les heures prévues et réelles.
- **Tableau de bord.** Il est rebranché sur l'API : affaires par phase, devis à relancer, alertes existantes. Les données de `demo.ts` ne sont plus utilisées.

### Pages retirées

- `PreDevis.tsx` (le scénario figé `note-01`).
- Les imports de `data/demo.ts`, ainsi que ce fichier lui-même s'il n'est plus utilisé.
- L'éditeur manuel `PreDevisEditeur` est **conservé** comme mode « saisie manuelle » (lien secondaire), parce que les tests e2e de la PR #39 l'utilisent. Il n'est plus le chemin principal.

### Fournisseurs de modèles

| Usage | Modèle | Repli |
| :--- | :--- | :--- |
| Extraction des notes et discussion | `LLM_FOURNISSEUR` existant (Ollama en développement, Groq `gpt-oss-120b` pour la vidéo) | Extraction sans LLM |
| Photo vers texte | Mistral OCR (`mistral-ocr-latest`, clé `MISTRAL_API_KEY`) | Message d'erreur clair, et saisie manuelle possible |
| Voix vers texte | Groq Whisper (`whisper-large-v3-turbo`, clé `GROQ_API_KEY`) | Message d'erreur clair, et saisie manuelle possible |

Les nouvelles clés sont transmises au backend dans `docker-compose.yml`, comme `GROQ_API_KEY`. Les nouvelles dépendances `mistralai` et `groq` sont ajoutées dans `requirements.txt`.

### Tests

- Extraction (avec un faux modèle) :
  - les notes 02 et 04 donnent les bonnes références ;
  - « âge du logement » apparaît en question pour la note 02 ;
  - « cuisine » est classée dans « à chiffrer plus tard » pour la note 04.
- Une référence inventée par le LLM est refusée et transformée en question.
- Pas de TVA calculée tant que le contexte est inconnu.
- API :
  - changement de phase ;
  - ajout de note ;
  - le brouillon de devis appelle le moteur, pas le LLM, pour les montants ;
  - la validation est refusée s'il reste une question ouverte.
- OCR et transcription : les clients externes sont simulés (faux client) ; on teste le chemin d'erreur.
- Les suites existantes (backend, Vitest, e2e) restent vertes. Les e2e qui visaient les pages de démo retirées sont adaptés.

### Ordre de construction (de façon à toujours avoir quelque chose à filmer)

1. Les tables, le seed des notes, les routes clients, affaires et notes, puis le pipeline et la fiche client.
2. L'extraction, le brouillon de devis et l'écran de revue, avec les questions et le PDF par la page existante. **C'est le cœur de la vidéo.**
3. La discussion avec le copilote dans l'écran de revue.
4. La photo (Mistral OCR) et la voix (Whisper).
5. Les modules factures, comptabilité et planning repris de Daryl, puis le tableau de bord rebranché et les pages de démo retirées.
6. Une répétition générale sur Groq, en surveillant le quota, puis le tournage.

Si le temps manque, on coupe dans cet ordre : le planning (étape 5), la voix (étape 4), puis la discussion (étape 3), qu'on remplace alors par le copilote existant sur sa propre page.

## Laissé au choix de la personne qui construit

- Le découpage des fichiers backend, par exemple `routes_affaires.py`, `services/ocr.py`, `copilote/extraction.py`.
- La forme exacte du prompt d'extraction et du schéma pydantic.
- Le style des composants, dans la limite de la charte existante.
- La migration du schéma.
  - `create_all` crée les nouvelles tables, mais n'ajoute pas de colonne à la table `devis` existante.
  - La solution la plus simple est de réinitialiser le volume SQLite (`backend-data`) une seule fois. Les devis de test locaux sont perdus, puis le seed recrée tout.
  - L'autre option est un petit `ALTER TABLE` au démarrage. C'est à trancher en construisant.
