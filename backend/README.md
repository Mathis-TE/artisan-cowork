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
- Tests : `python -m pytest -q`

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
  engine/         pricing.py (prix, pose, TVA, arrondis) · tva.py (règles RGE) · alerts.py (accords)
tests/            moteur de calcul + API
```

## Points à confirmer avec Bruno

- **Volets roulants (RGE-VOLET-04)** : la règle dit « Delta R > 0.22 » ; le code applique `>` strictement, donc le volet solaire (0.22) passe à 10 % et le volet Somfy (0.25) à 5,5 %. À valider.
- Les valeurs thermiques utilisées sont celles de la colonne `Coef_Uw_Thermique` du référentiel.
- Les remises d'accord ne modifient pas le prix de vente (PU = achat × coefficient, comme dans le référentiel) : elles servent aux alertes. À préciser si la remise doit réduire le prix d'achat.

## Pas encore fait

Extraction IA des notes de chantier, OCR des factures, import du suivi des devis / de la compta, génération PDF, graphe de connaissances, Docker Compose et CI (cf. CDCF §5.3–5.4).
