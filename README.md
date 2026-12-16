# artisan-cowork — Copilote Ateliers Michel

- `frontend/` : application React (voir `frontend/README.md`)
- `scripts/generer_donnees_demo.py` : lit les fichiers bruts de `data/` et produit `frontend/src/data/demo.json` (tout ce que l'API ne fournit pas encore)
- `backend/` : API FastAPI + SQLite (voir `backend/README.md`)
- `docs/` : cahier des charges, modélisation, charte graphique, [ontologie du graphe Neo4j](docs/ontologie_graphe.md)

## Lancer tout le projet avec Docker

Prérequis : Docker Desktop démarré. Pour le copilote (question au référentiel), un modèle local servi par [Ollama](https://ollama.com), installé sur la machine (hors Docker, pour profiter du GPU) :

```bash
ollama pull qwen3:8b              # environ 5 Go, une seule fois
cp .env.example .env              # LLM_FOURNISSEUR=ollama par défaut ; groq + GROQ_API_KEY en option
docker compose up -d --build
```

Sans clé, tout fonctionne sauf la page « Question au référentiel », qui l'indique.

| Quoi | Adresse |
| :--- | :--- |
| Application (front) | http://localhost:3000 |
| API | http://localhost:8000/api/health |
| Documentation interactive de l'API | http://localhost:8000/docs |
| Graphe de connaissances (Neo4j Browser, « No authentication ») | http://localhost:7474 |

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
docker compose down -v     # arrête et efface la base SQL et le graphe (rechargés depuis l'Excel au prochain lancement)
```

## Copilote et graphe de connaissances

- Graphe Neo4j du référentiel et règles explicitées : [docs/ontologie_graphe.md](docs/ontologie_graphe.md)
- Copilote (Ollama en local ou Groq, outils sur le graphe) et banc d'essai des 10 questions de Bruno : [docs/copilote.md](docs/copilote.md)

## Données des fichiers sources

Les pages qui n'ont pas encore de route API (suivi des devis, notes, comptabilité, factures, planning) lisent `frontend/src/data/demo.json`. Ce fichier est **généré** à partir de `data/`, sans saisie à la main :

```bash
python scripts/generer_donnees_demo.py   # à relancer si un fichier de data/ change
```

Les règles d'interprétation (statut « ok » = signé, dates sans année = 2026…) sont listées en tête du script. Les 6 factures scannées y sont transcrites depuis les images : il n'y a pas encore d'OCR automatique.

## Lancer sans Docker (développement)

```bash
# Terminal 1 — API
cd backend && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000

# Terminal 2 — front (rechargement à chaud, /api relayé vers :8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```
