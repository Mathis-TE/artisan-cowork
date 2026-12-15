# artisan-cowork — Copilote Ateliers Michel

- `frontend/` : application React (voir `frontend/README.md`) — **maquette**, données de démonstration
- `backend/` : API FastAPI + SQLite (voir `backend/README.md`)
- `docs/` : cahier des charges, modélisation, charte graphique

## Lancer tout le projet avec Docker

Prérequis : Docker Desktop démarré.

```bash
docker compose up -d --build
```

| Quoi | Adresse |
| :--- | :--- |
| Application (front) | http://localhost:3000 |
| API | http://localhost:8000/api/health |
| Documentation interactive de l'API | http://localhost:8000/docs |

Le front relaie `/api` vers le backend : http://localhost:3000/api/produits renvoie le catalogue. Le badge **« API connectée »** en haut à droite de l'application confirme que les deux communiquent.

Un port est déjà pris sur votre machine ? Changez-le à la volée :

```bash
FRONT_PORT=3001 API_PORT=8001 docker compose up -d     # PowerShell : $env:FRONT_PORT=3001; docker compose up -d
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
docker compose down        # arrête les conteneurs (la base SQLite est conservée)
docker compose down -v     # arrête et efface la base (elle sera rechargée depuis l'Excel au prochain lancement)
```

## Lancer sans Docker (développement)

```bash
# Terminal 1 — API
cd backend && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000

# Terminal 2 — front (rechargement à chaud, /api relayé vers :8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```
