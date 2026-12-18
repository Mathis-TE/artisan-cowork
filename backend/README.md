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
| GET | `/devis/{numero}` | Devis complet (lignes, majorations, ventilation TVA, mentions) |
| PUT | `/devis/{numero}` | Modifier client, lignes et contexte : rechiffré par le moteur, **validation de Bruno retirée** ; refusé (409) une fois envoyé |
| DELETE | `/devis/{numero}` | Supprimer un devis jamais envoyé (brouillon, refusé) ; refusé (409) sinon. Les numéros ne sont jamais réattribués |
| POST | `/devis/{numero}/valider` | Validation humaine de Bruno |
| PATCH | `/devis/{numero}/statut` | Changer le statut — **bloqué (409) tant que le devis n'est pas validé** ; passer en « relancé » incrémente le compteur de relances |
| PATCH | `/devis/{numero}/attestation` | Suivi de l'attestation de TVA réduite (à fournir / fournie / non fournie) |
| GET | `/graphe/catalogue` · `/graphe/produits/{ref}` · `/graphe/regles/{code}` | Référentiel lu dans le graphe Neo4j, avec sources |
| GET | `/graphe/tva?ref=…&contextes=logement_plus_2_ans` | TVA décidée par le graphe : règle, justification, sources |
| GET | `/graphe/majorations?contraintes=…` · `/graphe/accords` | Majorations de pose, accords en vigueur |
| GET / POST | `/notes-chantier` | Lister les notes et analyser une nouvelle note |
| POST | `/notes-chantier/upload` · `/notes-chantier/{note_id}/analyser` | Importer une note texte ou relancer son extraction |
| GET | `/crm/dashboard` · `/crm/clients` · `/crm/planning` | Indicateurs du CRM, clients et planning |
| GET | `/comptabilite/synthese` | Flux, TVA et marges des chantiers |
| POST | `/comptabilite/import-csv` | Importer un export comptable |
| GET | `/factures-fournisseurs` | Lister les factures fournisseurs |
| POST | `/factures-fournisseurs/scanner` | Extraire les informations d'une facture et contrôler les tarifs |
| POST | `/vocal/transcrire` | Mémo vocal (mp3, m4a, wav, webm, ogg ; 25 Mo max) transcrit par Whisper |
| POST | `/vocal/devis` | Transcription -> pré-devis rédigé par un LLM -> chiffré par le moteur et enregistré en **brouillon** |
| POST | `/vocal/audio-vers-devis` | Les deux étapes en un appel |
| POST | `/copilote/question` | Question en français : agent LangChain/LangGraph (Ollama, Hugging Face, Groq ou Gemini) qui appelle le graphe comme outil (voir `docs/copilote.md`) |

Le paramètre optionnel `?aujourdhui=2026-12-15` permet de rejouer les alertes à une date donnée (démo).

## Devis vocal

Le commercial dicte sa visite (page **Pré-devis › Depuis un mémo vocal**, ou un fichier audio) :

1. **Transcription** (`app/vocal/stt.py`) : Whisper `whisper-large-v3-turbo` hébergé par Groq (`STT_FOURNISSEUR=groq`,
   même `GROQ_API_KEY` que le copilote), ou `faster-whisper` sur la machine (`STT_FOURNISSEUR=local`, à installer à part), ou Gemini (`STT_FOURNISSEUR=gemini`, clé `GEMINI_API_KEY`).
   Un indice de vocabulaire (VR, galandage, Somfy, RAL…) améliore la reconnaissance des termes du métier.
2. **Rédaction** (`app/vocal/extraction.py`) : un second modèle (`DEVIS_LLM_FOURNISSEUR` ollama, groq ou gemini, et `DEVIS_LLM_MODEL` ; par défaut ceux du copilote) lit la
   transcription et renvoie une sortie structurée : client, ville, références **du catalogue**, quantités, majorations,
   contexte TVA, zones d'ombre. Il ne calcule aucun prix.
3. **Garde-fou** : références et codes inconnus écartés, matériau ou type de volet contradictoire avec ce qui a été dit
   signalé, âge du logement non dit signalé (TVA calculée pour un logement de plus de 2 ans).
4. **Chiffrage** : le moteur déterministe chiffre et enregistre le devis en brouillon ; Bruno le relit et le valide.

La transcription reste modifiable dans la page : corriger un mot puis régénérer remplace le brouillon précédent.

## Organisation

```
app/
  main.py         point d'entrée, CORS (front sur :5173)
  models.py       tables SQL
  schemas.py      contrat d'API (Pydantic) — miroir de frontend/src/data/types.ts
  routes.py       endpoints
  routes_metier.py  notes, CRM, planning, comptabilité et factures fournisseurs
  seed.py         chargement du référentiel Excel
  services/       ingestion des données métier et des fichiers importés
  graph/          graphe Neo4j : ontologie.py (savoir explicité) · extraction.py (Excel -> nœuds) · charger.py (script de chargement) · deriver.py (éligibilités calculées) · raisonnement.py (décision TVA sourcée)
  copilote/       outils.py (outils LangChain sur le graphe) · agent.py (agent LangGraph) · llm.py (modèles de chat et schéma Neo4jGraph) · evaluer.py (banc d'essai)
  routes_copilote.py  routes /graphe et /copilote
  vocal/          stt.py (transcription Whisper) · extraction.py (transcription -> pré-devis par LLM, garde-fou)
  routes_vocal.py routes /vocal (devis vocal)
  engine/         pricing.py (prix, pose, TVA, arrondis) · tva.py (règles RGE) · alerts.py (accords)
tests/            moteur de calcul + API
```
