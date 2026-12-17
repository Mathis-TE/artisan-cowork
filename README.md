# artisan-cowork — Copilote Ateliers Michel

[![CI](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml/badge.svg)](https://github.com/Mathis-TE/artisan-cowork/actions/workflows/ci.yml)

- `frontend/` : application React (voir `frontend/README.md`)
- `scripts/generer_donnees_demo.py` : lit les fichiers bruts de `data/` et produit `frontend/src/data/demo.json` (tout ce que l'API ne fournit pas encore)
- `backend/` : API FastAPI + SQLite (voir `backend/README.md`)
- `docs/` : cahier des charges, modélisation, charte graphique, [ontologie du graphe Neo4j](docs/ontologie_graphe.md)

## Lancer tout le projet avec Docker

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
git checkout feature/parcours-devis-assiste    # branche à tester avant la PR
```

Si vous avez déjà le dépôt : `git fetch && git checkout feature/parcours-devis-assiste && git pull`.

### 3. Créer le fichier `.env` et y mettre les clés API

Les clés vont **uniquement** dans un fichier `.env`, à la racine du projet, à côté de `docker-compose.yml`. Ce
fichier est ignoré par git : **ne jamais commiter une clé**, ni la coller dans le code, dans une issue ou sur Slack.

```bash
cp .env.example .env          # Windows PowerShell : Copy-Item .env.example .env
```

Puis ouvrez `.env` et remplissez :

```dotenv
LLM_FOURNISSEUR=groq
GROQ_API_KEY=gsk_...         # obligatoire pour le copilote, les notes vocales et le scan de factures
MISTRAL_API_KEY=             # facultatif (voir plus bas)
```

| Clé | À quoi elle sert | Où la créer | Coût |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | Copilote (modèle `openai/gpt-oss-120b`), extraction des notes pour le devis assisté, transcription des notes vocales (Whisper), lecture des photos et des factures | https://console.groq.com/keys : se connecter (compte Google ou GitHub), **Create API Key**, copier la clé `gsk_…` (elle n'est affichée qu'une fois) | Gratuit : 100 requêtes par jour pour le copilote et 8 000 jetons par minute |
| `MISTRAL_API_KEY` | OCR Mistral pour les photos et les factures. **Facultatif** : sans elle, ou si le compte n'a pas d'abonnement, l'application bascule toute seule sur Groq | https://console.mistral.ai/api-keys : **Create new key**. L'OCR exige d'activer la facturation du compte, sinon Mistral répond 402 | Payant à l'usage |

Le code lit ces variables ainsi : `docker-compose.yml` les transmet au conteneur `backend`, puis
`backend/app/copilote/llm.py` (copilote), `backend/app/ia/transcription.py` (vocal) et
`backend/app/ia/ocr.py` (photos, factures) les lisent avec `os.getenv`. **Il n'y a rien à modifier dans le
code**, seulement le `.env`.

Variante sans clé ni Internet : installez [Ollama](https://ollama.com), lancez `ollama pull qwen3:8b` (environ 5 Go)
et mettez `LLM_FOURNISSEUR=ollama`. C'est plus lent (environ une minute par devis) et moins précis. La photo, le
vocal et le scan de factures restent indisponibles sans `GROQ_API_KEY`.

### 4. Lancer

```bash
docker compose up -d --build     # 3 à 5 minutes la première fois
docker compose ps                # backend « healthy », frontend et neo4j « Up »
```

Au premier lancement, l'application charge toute seule :
- le référentiel Excel dans Neo4j et dans SQLite ;
- les 4 affaires de démo (Gaudin, Pasquier, SCI Tilleuls, Rouxel) ;
- la comptabilité 2026 ;
- le planning des poses.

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

### 5. Ce qu'il faut regarder sur cette branche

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
4. **Factures fournisseurs** : **Scanner une facture**, avec une image de `data/03-Factures-fournisseurs-scannees/`.
   Une facture aux totaux justes passe automatiquement au journal des achats de la **Comptabilité**.
5. **Alertes & brief** : toutes les alertes sont calculées depuis la base (factures, devis sans réponse, dérives du
   planning, accords fournisseurs), et chaque bouton ouvre la page concernée.
6. **Référentiel & partenaires** : ajouter, modifier ou supprimer un produit. La base et le graphe du copilote sont
   mis à jour ensemble.
7. **Planning des poses** : passer une affaire en « Signé » (ou son devis) crée ses poses « à planifier ». Bruno les
   planifie, puis saisit les heures réelles.
8. **Devis** : l'historique du tableur de suivi y est repris une fois pour toutes (badge « Ancien suivi »).

Les fichiers Excel de `data/` ne servent qu'au **premier démarrage**, comme import de départ. Ensuite, tout se fait
dans la plateforme : catalogue, accords, devis, planning et notes.

Pour repartir d'une base de démo propre (à faire aussi après les tests e2e, qui écrivent dans cette base) :

```bash
docker compose down && docker volume rm copilote-ateliers-michel_backend-data && docker compose up -d
```

### En cas de problème

| Symptôme | Solution |
| :--- | :--- |
| `Cannot connect to the Docker daemon` | Démarrer Docker Desktop. |
| « Question au référentiel » ou le devis signale un LLM non configuré | Vérifier `LLM_FOURNISSEUR` et `GROQ_API_KEY` dans `.env`, puis `docker compose up -d --build backend`. |
| Bandeau orange « Extraction simplifiée » sur le devis | Quota Groq par minute atteint : attendre 30 secondes, puis **Régénérer le devis**. |
| « Lecture impossible » sur la photo ou le vocal | Il manque `GROQ_API_KEY`. Pour le vocal, autoriser le micro pour `localhost:3000` dans le navigateur. |
| Les journaux du backend | `docker compose logs -f backend` |

### Tester

```bash
docker compose exec backend python -m pytest -q   # tests du moteur de calcul et de l'API
docker compose logs -f backend                    # suivre les journaux
docker compose ps                                 # état des conteneurs
```

Dans http://localhost:8000/docs, chaque route se teste avec « Try it out », par exemple `POST /api/pre-devis/calculer`.

### Arrêter

```bash
docker compose down        # arrête les conteneurs (la base SQLite est conservée)
docker compose down -v     # arrête et efface la base SQL et le graphe (rechargés depuis l'Excel au prochain lancement)
```

## Déployer en ligne

Neo4j sur AuraDB Free, backend et frontend sur Railway : les étapes, les variables à régler et les points
d'attention sont dans [`docs/deploiement-railway.md`](docs/deploiement-railway.md).

## Tests, CI/CD et suivi des tâches

Les tâches sont suivies dans le [tableau GitHub Projects](https://github.com/users/Mathis-TE/projects/2) : une issue par tâche, fermée quand elle est livrée. Chaque issue indique les tests automatisés qui la couvrent.

| Niveau | Outil | Où | Lancer |
| :--- | :--- | :--- | :--- |
| Backend (moteur, 9 règles, API, graphe, copilote avec LLM simulé, nettoyage des données) | pytest + ruff | `backend/tests/` | `cd backend && ruff check . && python -m pytest` |
| Graphe Neo4j (tests ignorés sans base) | pytest | `backend/tests/test_graphe_*.py` | `NEO4J_TEST_URI=bolt://localhost:7687 python -m pytest` |
| Front (formats, libellés, client API) | Vitest + oxlint | `frontend/src/**/*.test.ts` | `cd frontend && npm run lint && npm test` |
| Bout en bout (appli complète) | Playwright | `frontend/e2e/` | `docker compose up -d --build backend frontend` puis `cd frontend && npx playwright install chromium && npm run test:e2e` |

**Tâches à faire :** leurs tests d'acceptation existent déjà, marqués `xfail` (`backend/tests/test_a_faire.py`). Ils ne bloquent pas la CI. Quand la tâche est livrée, pytest affiche `XPASS` : retirez le marqueur pour que le test la protège.

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), sur chaque pull request et chaque push sur `main` : job *Backend* (ruff + pytest avec un Neo4j jetable), job *Frontend* (oxlint + Vitest + build), puis job *Docker compose + E2E* (build des images, `docker compose up`, Playwright ; rapport téléchargeable dans les artefacts du run).

**CD** ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)), après une CI verte sur `main` : publication des images `backend` et `frontend` sur `ghcr.io`, puis, si la variable de dépôt `APP_URL` (URL Railway) est définie, vérification de l'appli en ligne (`/api/health` et tests E2E en lecture seule). Railway redéploie depuis GitHub avec l'option « Wait for CI ».

## Copilote et graphe de connaissances

- Graphe Neo4j du référentiel et règles explicitées : [docs/ontologie_graphe.md](docs/ontologie_graphe.md)
- Copilote (Ollama en local ou Groq, outils sur le graphe) et banc d'essai des 10 questions de Bruno : [docs/copilote.md](docs/copilote.md)

## Données des fichiers sources

Au démarrage, l'API charge elle-même les fichiers de `data/` : le référentiel Excel, les notes de chantier, l'export
comptable CSV et le planning Excel. Les factures scannées sont lues à la demande, par OCR. Seules les alertes CRM du
front lisent encore `frontend/src/data/demo.json`, généré par `python scripts/generer_donnees_demo.py`.

## Lancer sans Docker (développement)

```bash
# Terminal 1 — API
cd backend && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000

# Terminal 2 — front (rechargement à chaud, /api relayé vers :8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```
