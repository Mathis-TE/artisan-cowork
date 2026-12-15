# Copilote Ateliers Michel — Back-end

API REST en **FastAPI + SQLite**, conforme à `docs/modelisation_et_architecture.md` et au CDCF §5.1.
Règle d'or : **tous les calculs de prix sont faits par du code déterministe testé** (`app/engine/`), jamais par un LLM.

## Démarrer

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # http://localhost:8000
```

- Documentation interactive : http://localhost:8000/docs
- Au premier lancement, la base SQLite (`backend/data/app.db`) est créée et remplie depuis `data/2-Referentiels-Ateliers-Michel (1).xlsx`.
- Tests : `python -m pytest -q` (les tests Neo4j sont ignorés sans `NEO4J_TEST_URI`, voir `tests/test_graphe_neo4j.py`)
- Graphe : `NEO4J_URI=bolt://localhost:7687 python -m app.graph.charger` recharge le référentiel dans Neo4j (voir `docs/ontologie_graphe.md`)

## Routes (préfixe `/api`)

| Méthode | Route | Rôle |
| :--- | :--- | :--- |
| GET | `/health` | Vérifier que l'API tourne |
| GET | `/produits` | Catalogue (14 produits) |
| GET | `/regles` | Règles RGE / TVA / majorations (9 règles) |
| GET | `/accords` | Accords fournisseurs (actif seulement si non expiré) |
| GET | `/alertes` | Accords expirés ou proches de l'expiration (J-60 / J-30 / J-7), attestations TVA manquantes |
| POST | `/pre-devis/calculer` | Chiffrage à blanc : prix, pose majorée, TVA par taux, TTC, mentions obligatoires, alertes |
| GET / POST | `/devis` | Lister / enregistrer un devis (créé en **brouillon**) |
| POST | `/devis/{numero}/valider` | Validation humaine de Bruno |
| PATCH | `/devis/{numero}/statut` | Changer le statut — **bloqué (409) tant que le devis n'est pas validé** |

Le paramètre optionnel `?aujourdhui=2026-12-15` permet de rejouer les alertes à une date donnée (démo).

## Organisation

```
app/
  main.py         point d'entrée, CORS (front sur :5173)
  models.py       tables SQL
  schemas.py      contrat d'API (Pydantic) — miroir de frontend/src/data/types.ts
  routes.py       endpoints
  seed.py         chargement du référentiel Excel
  graph/          graphe Neo4j : ontologie.py (savoir explicité) · extraction.py (Excel -> nœuds) · charger.py (script de chargement) · deriver.py (éligibilités calculées) · raisonnement.py (décision TVA sourcée)
  engine/         pricing.py (prix, pose, TVA, arrondis) · tva.py (règles RGE) · alerts.py (accords)
tests/            moteur de calcul + API
```
