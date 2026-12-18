# artisan-cowork — Copilote Ateliers Michel

[![CI](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml/badge.svg)](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml)

- `frontend/` : application React (voir `frontend/README.md`)
- `scripts/generer_donnees_demo.py` : lit les fichiers bruts de `data/` et produit `frontend/src/data/demo.json` (tout ce que l'API ne fournit pas encore)
- `backend/` : API FastAPI + SQLite (voir `backend/README.md`)
- `docs/` : cahier des charges, modélisation, charte graphique, [ontologie du graphe Neo4j](docs/ontologie_graphe.md)

## Lancer tout le projet avec Docker

Prérequis : Docker Desktop démarré. Pour le copilote (question au référentiel), un modèle local servi par [Ollama](https://ollama.com), installé sur la machine (hors Docker, pour profiter du GPU) :

```bash
ollama pull qwen3:8b              # environ 5 Go, une seule fois
cp .env.example .env              # LLM_FOURNISSEUR=ollama par défaut
docker compose up -d --build
```

Avec Ollama, aucune clé API n'est nécessaire : le modèle local doit être lancé. Pour utiliser Hugging Face, Groq ou Gemini, sélectionnez le fournisseur et renseignez son jeton dans `.env` (voir `.env.example`).

| Quoi | Adresse |
| :--- | :--- |
| Application (front) | http://localhost:3000 |
| API | http://localhost:8000/api/health |
| Documentation interactive de l'API | http://localhost:8000/docs |
| Graphe de connaissances (Neo4j Browser, « No authentication ») | http://localhost:7474 |

Le front relaie `/api` vers le backend : http://localhost:3000/api/produits renvoie le catalogue et http://localhost:3000/api/health permet de vérifier que l'API répond bien à travers nginx.

Un port est déjà pris sur votre machine ? Changez-le à la volée :

```bash
FRONT_PORT=3001 API_PORT=8001 docker compose up -d     # PowerShell : $env:FRONT_PORT=3001; $env:API_PORT=8001; docker compose up -d
```

### Tester

```bash
docker compose exec backend python -m pytest -q   # tests du moteur de calcul et de l'API
docker compose logs -f backend                    # suivre les journaux
docker compose ps                                 # état des conteneurs
```

Dans http://localhost:8000/docs, chaque route se teste avec « Try it out », par exemple `POST /api/pre-devis/calculer`.

### Arrêter

```bash
docker compose down        # arrête les conteneurs (les volumes sont conservés)
docker compose down -v     # efface les volumes : base SQL, graphe et fichiers importés
```

## Tests, CI/CD et suivi des tâches

Les tâches sont suivies dans le [tableau GitHub Projects](https://github.com/users/Mathis-TE/projects/2) : une issue par tâche, fermée quand elle est livrée. Chaque issue indique les tests automatisés qui la couvrent.

| Niveau | Outil | Où | Lancer |
| :--- | :--- | :--- | :--- |
| Backend (moteur, 9 règles, API, graphe, copilote avec LLM simulé, nettoyage des données) | pytest + ruff | `backend/tests/` | `cd backend && ruff check . && python -m pytest` |
| Graphe Neo4j (tests ignorés sans base) | pytest | `backend/tests/test_graphe_*.py` | `NEO4J_TEST_URI=bolt://localhost:7687 python -m pytest` |
| Front (formats, libellés, client API) | Vitest + oxlint | `frontend/src/**/*.test.ts` | `cd frontend && npm run lint && npm test` |
| Bout en bout (appli complète) | Playwright | `frontend/e2e/` | `docker compose up -d --build backend frontend` puis `cd frontend && npx playwright install chromium && npm run test:e2e` |

**Tâches à faire :** leurs tests d'acceptation sont marqués `xfail` (`backend/tests/test_a_faire.py`). Ils ne bloquent pas la CI. Quand la tâche est livrée, pytest affiche `XPASS` : retirez le marqueur pour que le test la protège. Les parcours front livrés sont exécutés avec Playwright (`frontend/e2e/acceptation.spec.ts`).

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), sur chaque pull request et chaque push sur `main` : job *Backend* (ruff + pytest avec un Neo4j jetable), job *Frontend* (oxlint + Vitest + build), puis job *Docker compose + E2E* (build des images, `docker compose up`, Playwright ; rapport téléchargeable dans les artefacts du run).

**CD** ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)), après une CI verte sur `main` : publication des images `backend` et `frontend` sur `ghcr.io`, puis, si la variable de dépôt `APP_URL` (URL Railway) est définie, vérification de l'appli en ligne (`/api/health` et tests E2E en lecture seule). Railway redéploie depuis GitHub avec l'option « Wait for CI ».

## Copilote et graphe de connaissances

- Graphe Neo4j du référentiel et règles explicitées : [docs/ontologie_graphe.md](docs/ontologie_graphe.md)
- Copilote (Ollama, Hugging Face, Groq ou Gemini, outils sur le graphe) et banc d'essai des 10 questions de Bruno : [docs/copilote.md](docs/copilote.md)

## Données des fichiers sources

Les vues CRM, notes, comptabilité et factures utilisent désormais des routes API. Le fichier `frontend/src/data/demo.json` sert notamment de repli pour l'affichage du tableau de bord et de la comptabilité. Il est **généré** à partir de `data/`, sans saisie à la main :

```bash
python scripts/generer_donnees_demo.py   # à relancer si un fichier de data/ change
```

Les règles d'interprétation (statut « ok » = signé, dates sans année = 2026…) sont listées en tête du script. Les 6 factures scannées y sont transcrites depuis les images. Pour les nouveaux imports, l'API propose également une extraction OCR via Hugging Face, avec un repli déterministe pour les scans connus.

## Lancer sans Docker (développement)

```bash
# Terminal 1 — API
cd backend
python -m venv .venv
source .venv/bin/activate          # PowerShell : .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000

# Terminal 2 — front (rechargement à chaud, /api relayé vers :8000)
cd frontend && npm ci && npm run dev   # http://localhost:5173
```
