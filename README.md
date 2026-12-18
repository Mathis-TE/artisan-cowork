# artisan-cowork — Copilote Ateliers Michel

[![CI](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml/badge.svg)](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml)

Application web qui aide Bruno, codirigeant des Ateliers Michel, à chiffrer ses devis et à piloter son activité.

**Plateforme en ligne : https://frontend-production-a31b468e.up.railway.app** (accès protégé : les
identifiants sont dans ce [dossier Drive privé](https://drive.google.com/drive/folders/1bVI-L4cth2U3rd-Dr7qQlLYncOQsIQOu),
ouvert aux correcteurs).

**Vidéo de démonstration** : elle est dans le même [dossier Drive privé](https://drive.google.com/drive/folders/1bVI-L4cth2U3rd-Dr7qQlLYncOQsIQOu).

![Tableau de bord du Copilote Ateliers Michel : affaires en cours, devis, taux de signature, chiffre facturé et pipeline des affaires](docs/captures/tableau-de-bord.png)

**Sommaire** · [Contexte](#contexte) · [Solution proposée](#solution-proposée) · [Architecture](#architecture) ·
[Démarrage rapide](#démarrage-rapide-avec-docker) ·
[Visite guidée](#visite-guidée) · [En cas de problème](#en-cas-de-problème) ·
[Développement et tests](#développement-et-tests) · [Déployer en ligne](#déployer-en-ligne) ·
[Documentation](#documentation)

## Contexte

Les Ateliers Michel sont une entreprise de menuiserie RGE installée à Angers. Ils établissent environ **1 100 devis
par an**. Bruno, codirigeant et chiffreur, les rédige à la main, le soir, en **75 minutes en moyenne**. Pour chacun,
il croise des sources dispersées et peu fiables :

- des tableurs de suivi et de tarifs, avec doublons, formats de date mélangés et TVA ambiguë ;
- un référentiel de produits, de règles RGE et TVA et d'accords fournisseurs ;
- des notes de chantier écrites ou dictées, pleines d'abréviations et d'informations manquantes ;
- d'anciens devis PDF aux mises en page variables, dont certains avec une TVA réduite sans attestation ;
- des factures fournisseurs scannées et un export comptable.

Le risque est double : du temps perdu chaque soir, et des erreurs coûteuses, comme une TVA à 5,5 % appliquée sans
justificatif ou un accord fournisseur expiré sans que personne ne le voie.

## Solution proposée

Une seule application web, accessible par une URL, qui rassemble ces sources et prépare le travail de Bruno. Bruno
garde la main : **aucun prix ni devis ne part sans sa validation**, et chaque calcul cite la règle ou la source
appliquée.

| Module | Ce qu'il apporte à Bruno |
| :--- | :--- |
| **Tableau de bord** | L'essentiel du jour : affaires à chiffrer, devis, taux de signature, chiffre facturé, alertes. |
| **Affaires** | Un pipeline de type CRM, du premier contact à la signature, avec une fiche par client et ses notes de chantier. |
| **Devis assisté** | À partir des notes (saisies, photographiées ou dictées), le copilote propose les lignes ; le moteur de calcul applique prix, pose, majorations et TVA ; Bruno vérifie chaque ligne et génère le PDF. |
| **Question au référentiel** | Bruno pose une question en français (« ce volet peut-il passer à 5,5 % ? ») ; le copilote répond à partir du graphe de connaissances et cite ses sources : fichier, onglet, ligne, règle. |
| **Factures fournisseurs** | Une facture scannée est lue par OCR ; chaque ligne est reliée au catalogue et comparée au prix négocié dans l'accord fournisseur, puis la facture passe au journal des achats. |
| **Comptabilité** | Facturé, encaissé, achats, TVA et marge par chantier, à partir de l'export du cabinet comptable et des factures scannées. |
| **Planning des poses** | Les poses créées à la signature, planifiées par Bruno, avec les heures prévues et réelles. |
| **Référentiel & partenaires** | Catalogue et accords fournisseurs modifiables ; la base et le graphe du copilote restent alignés. |
| **Alertes & brief** | Factures à traiter, devis sans réponse, dérives du planning, accords qui expirent. |

Le pipeline des affaires : Bruno fait glisser une affaire d'une colonne à l'autre, et ouvre la fiche client pour
ajouter des notes et générer le devis.

![Pipeline des affaires en kanban : colonnes Premier contact, Visite, Devis à faire, Devis envoyé, Signé, Perdu](docs/captures/pipeline-affaires.png)

## Architecture

![Architecture du Copilote Ateliers Michel : interface React, API FastAPI, SQLite, Neo4j AuraDB et Groq](docs/architecture/architecture.png)

| Brique | Outils | Rôle |
| :--- | :--- | :--- |
| Interface web | React 19, TypeScript, Vite, nginx | Les écrans de Bruno. En ligne, nginx sert l'interface et relaie `/api` vers l'API. |
| API | FastAPI (Python), Pydantic, SQLAlchemy | Domaines métier, moteur de calcul (prix, pose, TVA), copilote, notes et factures. |
| Copilote | LangGraph, LangChain | Agent qui choisit ses outils de lecture du graphe ; des garde-fous écartent toute affirmation sans appui. |
| Base de données | SQLite | Devis, clients, factures, planning. |
| Graphe de connaissances | Neo4j (AuraDB en ligne) | Produits, règles RGE et TVA, accords fournisseurs. Toujours aligné sur la base. |
| IA | Groq | `gpt-oss-120b` pour le copilote et l'extraction des notes, Whisper pour les vocaux, Qwen pour l'OCR des photos et des factures. |
| Hébergement | Railway, Neo4j AuraDB Free | L'interface est le seul service exposé sur Internet. |

Le schéma se modifie dans [Excalidraw](https://excalidraw.com) : ouvrez
[`docs/architecture/architecture.excalidraw`](docs/architecture/architecture.excalidraw) (menu ☰ → *Ouvrir*), puis
réexportez le PNG (☰ → *Exporter l'image* → PNG, échelle 2×) sous `docs/architecture/architecture.png`.

Le graphe de connaissances, tel qu'il est chargé dans Neo4j AuraDB. Les produits sont reliés à leur fournisseur, à leur
catégorie, aux règles RGE et TVA qui s'y appliquent et aux appellations utilisées par Bruno (alias). Les fournisseurs
sont reliés à leurs accords négociés. C'est ce graphe que le copilote parcourt pour répondre et citer ses sources (détail dans
[`docs/ontologie_graphe.md`](docs/ontologie_graphe.md)).

![Graphe de connaissances dans Neo4j : produits, fournisseurs, règles RGE et TVA, accords, catégories et alias](docs/captures/graphe-neo4j.png)

Organisation du dépôt :

| Dossier | Contenu |
| :--- | :--- |
| [`frontend/`](frontend/README.md) | Application React, tests Vitest et Playwright |
| [`backend/`](backend/README.md) | API FastAPI, moteur de calcul, copilote, graphe Neo4j, tests pytest |
| `data/` | Fichiers d'origine de Bruno (Excel, CSV, notes, factures scannées), importés au premier démarrage |
| `docs/` | Architecture, cahier des charges, ontologie du graphe, copilote, déploiement, démo |
| `scripts/` | `generer_donnees_demo.py` : produit `frontend/src/data/demo.json` (alertes CRM du front) |

## Démarrage rapide avec Docker

### 1. Installer les prérequis

| Outil | Pourquoi | Où le trouver |
| :--- | :--- | :--- |
| **Git** | Récupérer le code | https://git-scm.com/downloads |
| **Docker Desktop** (avec Docker Compose) | Lance l'API, le front et Neo4j : pas besoin d'installer Python, Node ni Neo4j | https://www.docker.com/products/docker-desktop/ |
| *Facultatif* : **Node.js 22+** | Seulement pour lancer les tests du front (`npm test`, Playwright) | https://nodejs.org |
| *Facultatif* : **Ollama** | Seulement pour faire tourner le copilote en local, sans clé | https://ollama.com |

Docker Desktop doit être **démarré** (l'icône de la baleine est active) avant toute commande `docker`.

### 2. Récupérer le code

```bash
git clone https://github.com/Mathis-TE/artisan-cowork.git
cd artisan-cowork
```

Si vous avez déjà le dépôt : `git checkout main && git pull`.

### 3. Créer le fichier `.env` et y mettre la clé API

Les clés vont **uniquement** dans un fichier `.env`, à la racine du projet, à côté de `docker-compose.yml`. Ce
fichier est ignoré par git : **ne jamais commiter une clé**, ni la coller dans le code, dans une issue ou sur Slack.

```bash
cp .env.example .env          # Windows PowerShell : Copy-Item .env.example .env
```

Puis ouvrez `.env` et remplissez :

```dotenv
LLM_FOURNISSEUR=groq
GROQ_API_KEY=gsk_...         # obligatoire pour le copilote, les notes vocales et le scan de factures
```

| Clé | À quoi elle sert | Où la créer | Coût |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | Copilote (modèle `openai/gpt-oss-120b`), extraction des notes pour le devis assisté, transcription des notes vocales (Whisper), lecture des photos et des factures (Qwen) | https://console.groq.com/keys : se connecter (compte Google ou GitHub), **Create API Key**, copier la clé `gsk_…` (elle n'est affichée qu'une fois) | Gratuit : 100 requêtes par jour pour le copilote et 8 000 jetons par minute |

`docker-compose.yml` transmet ces variables au conteneur `backend`, où `backend/app/copilote/llm.py` (copilote),
`backend/app/ia/transcription.py` (vocal) et `backend/app/ia/ocr.py` (photos, factures) les lisent. **Il n'y a rien
à modifier dans le code**, seulement le `.env`.

Variante sans clé ni Internet : installez [Ollama](https://ollama.com), lancez `ollama pull qwen3:8b` (environ 5 Go)
et mettez `LLM_FOURNISSEUR=ollama`. C'est plus lent (environ une minute par devis) et moins précis. La photo, le
vocal et le scan de factures restent indisponibles sans `GROQ_API_KEY`.

### 4. Lancer

```bash
docker compose up -d --build     # 3 à 5 minutes la première fois
docker compose ps                # backend « healthy », frontend et neo4j « Up »
```

Au premier lancement, l'API charge elle-même les fichiers de `data/` :
- le référentiel Excel, dans Neo4j et dans SQLite ;
- les 4 affaires de démo (Gaudin, Pasquier, SCI Tilleuls, Rouxel) et leurs notes de chantier ;
- la comptabilité 2026 (export CSV) ;
- le planning des poses.

Ces fichiers ne servent qu'à ce **premier démarrage**. Ensuite, tout se fait dans la plateforme : catalogue,
accords, devis, planning et notes. Les factures scannées sont lues à la demande, par OCR.

| Quoi | Adresse |
| :--- | :--- |
| **Application** | http://localhost:3000 |
| API | http://localhost:8000/api/health |
| Documentation interactive de l'API | http://localhost:8000/docs |
| Graphe de connaissances (Neo4j Browser) | http://localhost:7474 : choisir « No authentication », puis **Connect** |

Le badge **« API connectée »**, en haut à droite de l'application, confirme que le front joint l'API.

**Après une modification du `.env`**, relancez `docker compose up -d --build backend` : un simple `restart` ne
recharge pas le modèle.

Un port est déjà pris sur votre machine ? Changez-le à la volée :

```bash
FRONT_PORT=3001 API_PORT=8001 docker compose up -d     # PowerShell : $env:FRONT_PORT=3001; docker compose up -d
```

### 5. Arrêter ou repartir de zéro

```bash
docker compose down        # arrête les conteneurs (la base SQLite est conservée)
docker compose down -v     # arrête et efface la base SQL et le graphe (rechargés depuis l'Excel au prochain lancement)
```

Pour repartir d'une base de démo propre, à faire aussi après les tests de bout en bout, qui écrivent dans cette
base :

```bash
docker compose down && docker volume rm copilote-ateliers-michel_backend-data && docker compose up -d
```

## Visite guidée

La vidéo de démonstration est dans le [dossier Drive privé](https://drive.google.com/drive/folders/1bVI-L4cth2U3rd-Dr7qQlLYncOQsIQOu).
Le scénario complet, clic par clic, est dans [docs/demo/scenario-video.md](docs/demo/scenario-video.md). En bref :

1. **Affaires** : le pipeline des affaires, de type CRM. Cliquez sur **Pasquier** pour ouvrir sa fiche client et
   ses notes.
2. **Ajout d'une note** par saisie, par fichier texte, par photo
   ([docs/demo/note-pasquier-photo.jpg](docs/demo/note-pasquier-photo.jpg)) ou par la voix (bouton Enregistrer).
3. **Générer un devis** :
   - le copilote lit les notes, et le moteur calcule ;
   - répondez aux questions sur la TVA ;
   - cochez chaque ligne dans la colonne « Vérifié » ;
   - posez vos questions au copilote ;
   - cliquez sur **Valider et générer le PDF**.
4. **Question au référentiel** : posez une question au copilote. La réponse cite ses sources : fichier, onglet,
   ligne, règle.
5. **Factures fournisseurs** : **Scanner une facture**, avec une image de `data/03-Factures-fournisseurs-scannees/`.
   Une facture aux totaux justes passe automatiquement au journal des achats de la **Comptabilité**.
6. **Alertes & brief** : toutes les alertes sont calculées depuis la base (factures, devis sans réponse, dérives du
   planning, accords fournisseurs), et chaque bouton ouvre la page concernée.
7. **Référentiel & partenaires** : ajouter, modifier ou supprimer un produit. La base et le graphe du copilote sont
   mis à jour ensemble.
8. **Planning des poses** : passer une affaire en « Signé » (ou son devis) crée ses poses « à planifier ». Bruno les
   planifie, puis saisit les heures réelles.
9. **Devis** : l'historique du tableur de suivi y est repris une fois pour toutes (badge « Ancien suivi »).

## En cas de problème

| Symptôme | Solution |
| :--- | :--- |
| `Cannot connect to the Docker daemon` | Démarrer Docker Desktop. |
| « Question au référentiel » ou le devis signale un LLM non configuré | Vérifier `LLM_FOURNISSEUR` et `GROQ_API_KEY` dans `.env`, puis `docker compose up -d --build backend`. |
| Bandeau orange « Extraction simplifiée » sur le devis | Quota Groq par minute atteint : attendre 30 secondes, puis **Régénérer le devis**. |
| « Lecture impossible » sur la photo ou le vocal | Il manque `GROQ_API_KEY`. Pour le vocal, autoriser le micro pour `localhost:3000` dans le navigateur. |
| Comprendre une erreur de l'API | `docker compose logs -f backend` |

## Développement et tests

### Lancer sans Docker

```bash
# Terminal 1 — API
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000   (Windows : .venv\Scripts\activate)

# Terminal 2 — front (rechargement à chaud, /api relayé vers :8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```

### Tests

| Niveau | Outil | Où | Lancer |
| :--- | :--- | :--- | :--- |
| Backend (moteur, 9 règles, API, graphe, copilote avec LLM simulé, nettoyage des données) | pytest + ruff | `backend/tests/` | `cd backend && ruff check . && python -m pytest` |
| Graphe Neo4j (tests ignorés sans base) | pytest | `backend/tests/test_graphe_*.py` | `NEO4J_TEST_URI=bolt://localhost:7687 python -m pytest` |
| Front (formats, libellés, client API) | Vitest + oxlint | `frontend/src/**/*.test.ts` | `cd frontend && npm run lint && npm test` |
| Bout en bout (appli complète) | Playwright | `frontend/e2e/` | `docker compose up -d --build backend frontend` puis `cd frontend && npx playwright install chromium && npm run test:e2e` |

Avec Docker, les tests du backend se lancent aussi dans le conteneur : `docker compose exec backend python -m pytest -q`.
Dans http://localhost:8000/docs, chaque route se teste avec « Try it out », par exemple `POST /api/pre-devis/calculer`.

**Tâches à faire :** leurs tests d'acceptation existent déjà, marqués `xfail` (`backend/tests/test_a_faire.py`). Ils
ne bloquent pas la CI. Quand la tâche est livrée, pytest affiche `XPASS` : retirez le marqueur pour que le test la
protège.

### CI/CD et suivi des tâches

Les tâches sont suivies dans le [tableau GitHub Projects](https://github.com/users/Mathis-TE/projects/2) : une issue
par tâche, fermée quand elle est livrée. Chaque issue indique les tests automatisés qui la couvrent.

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), sur chaque pull request et chaque push sur `main` :
job *Backend* (ruff + pytest avec un Neo4j jetable), job *Frontend* (oxlint + Vitest + build), puis job
*Docker compose + E2E* (build des images, `docker compose up`, Playwright ; rapport téléchargeable dans les
artefacts du run).

**CD** ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)), après une CI verte sur `main` : publication des
images `backend` et `frontend` sur `ghcr.io`, puis, si la variable de dépôt `APP_URL` (URL Railway) est définie,
vérification de l'appli en ligne (`/api/health` et tests E2E en lecture seule).

## Déployer en ligne

Neo4j sur AuraDB Free, backend et frontend sur Railway : les étapes, les variables à régler et les points
d'attention sont dans [`docs/deploiement-railway.md`](docs/deploiement-railway.md).

Pour redéployer à la main avec la CLI Railway, depuis la racine du dépôt :

```bash
railway up ./frontend --path-as-root --service frontend   # l'interface : n'envoyer que le dossier frontend
railway up --service backend                              # l'API : construite depuis la racine (backend/Dockerfile)
```

Sans `./frontend --path-as-root`, Railway reçoit tout le dépôt et ne trouve pas comment construire l'interface.

## Documentation

| Document | Contenu |
| :--- | :--- |
| [Architecture du backend](docs/architecture-backend.md) | Découpage par domaine, couches routes / service / dépôts, choix et recettes |
| [Ontologie du graphe](docs/ontologie_graphe.md) | Graphe Neo4j du référentiel et règles explicitées |
| [Copilote](docs/copilote.md) | Agent, outils sur le graphe, Ollama ou Groq, banc d'essai des 10 questions de Bruno |
| [Évaluation du copilote](docs/evaluation_copilote.md) | Résultats du banc d'essai |
| [Cahier des charges fonctionnel](docs/cahier_des_charges_fonctionnel.md) | Besoins de Bruno |
| [Modélisation et architecture](docs/modelisation_et_architecture.md) | Modèle de données et choix d'architecture |
| [Charte graphique](docs/charte_graphique.md) | Couleurs, polices et composants de l'interface |
| [Déploiement Railway](docs/deploiement-railway.md) | Mise en ligne pas à pas |
| [Scénario de la vidéo](docs/demo/scenario-video.md) | Démonstration clic par clic |
