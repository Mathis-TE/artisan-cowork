# Architecture du backend

Le backend (FastAPI) est découpé **par domaine métier**. Chaque domaine a la même forme, en trois couches :

| Couche | Fichier | Rôle | Ne fait jamais |
| :--- | :--- | :--- | :--- |
| Routes | `routes.py` | Reçoit la requête HTTP, appelle le service, renvoie sa réponse | Aucune règle métier, aucune requête SQL |
| Service | `service.py` | Les règles métier (une classe `ServiceXxx`) | Ne connaît pas HTTP : il lève des erreurs métier |
| Dépôts | `depots.py` | Les accès à la base (une classe `DepotXxx` par table principale) | Ne fait pas de `commit` : c'est le service qui décide |

Pour trouver où modifier quelque chose, on part donc du domaine, puis de la couche.

## Arborescence

```
backend/app/
  main.py            création de l'application, démarrage, liste des routes
  dependances.py     assemblage : chaque route reçoit un service déjà construit (injection FastAPI)
  models.py          tables SQL (SQLAlchemy)
  schemas.py         contrat de l'API (Pydantic), miroir de frontend/src/api
  database.py        connexion SQLite, ajout des colonnes manquantes

  socle/             briques communes
    erreurs.py         ErreurMetier et ses sous-classes (Introuvable 404, Conflit 409, DonneeInvalide 422…)
    depot.py           Depot[T] : trouver, obtenir (404 si absent), ajouter, supprimer
    fichiers.py        StockageFichiers : contrôle et conservation des photos, vocaux et scans

  domaines/
    referentiel/       catalogue produits, fournisseurs, accords, règles   ServiceCatalogue, ServiceAccords
    devis/             chiffrage, numérotation, cycle de vie                MoteurChiffrage, Numerotation, ServiceDevis
    affaires/          pipeline, clients, notes, devis assisté              ServiceAffaires, ServiceNotes, AssistantDevis, CycleAffaire
    planning/          poses prévues et réalisées                           ServicePlanning
    comptabilite/      synthèse, import du cabinet, journal des achats      ServiceComptabilite, JournalAchats
    factures/          factures fournisseurs scannées                        ServiceFactures
    alertes/           une classe par source d'alertes                       ServiceAlertes, SourceAlertes
    copilote/          outils du graphe et questions au LLM                  ServiceGraphe, ServiceCopilote

  ia/                fournisseurs d'IA externes, derrière une interface commune
    ocr.py             LecteurImage -> OcrMistral, VisionGroq, LecteurAvecRepli
    transcription.py   Transcripteur -> WhisperGroq
  imports/           chargement initial depuis les fichiers de Bruno (Excel, CSV, notes), une seule fois
  graph/             graphe Neo4j : ontologie, chargement, raisonnement, SynchroGraphe (base -> graphe)
  copilote/          agent LangGraph, outils, extraction des notes par le LLM
  engine/            moteur de calcul déterministe (prix, pose, TVA) : fonctions pures, sans état
```

## Les choix et leur raison

**Les erreurs métier ne connaissent pas HTTP.** Un service lève `Conflit("Devis envoyé : il ne se modifie plus.")`.
Un seul gestionnaire, installé dans `main.py`, le transforme en réponse 409 avec ce message. Le service reste donc
utilisable hors de l'API (scripts, tests), et le code HTTP de chaque cas est écrit à un seul endroit.

**Les dépendances sont injectées.** `dependances.py` construit chaque service avec ses collaborateurs : session,
graphe, modèle du copilote, OCR, transcription, stockage. Dans un test, on remplace un maillon sans toucher au code :

```python
app.dependency_overrides[get_lecteur_image] = lambda: LecteurFixe("baie 240 alu")
```

Les faux fournisseurs réutilisables sont dans `backend/tests/faux.py`.

**Un fournisseur d'IA se remplace sans toucher aux domaines.** `ServiceNotes` demande un `LecteurImage` et ignore
lequel il reçoit. La bascule Mistral → Groq est elle-même un lecteur (`LecteurAvecRepli`). Pour ajouter un
fournisseur, on écrit une sous-classe et on l'ajoute à `lecteur_depuis_env` dans `ia/ocr.py`.

**La base et le graphe ne divergent jamais.** `SynchroGraphe.enregistrer` aligne d'abord le graphe et valide
ensuite la base. Si Neo4j ne répond pas, la modification est annulée et l'API renvoie 503.

**La numérotation des devis est protégée.** `Numerotation` attribue le numéro et enregistre le devis sous un verrou
commun : deux validations simultanées ne peuvent pas prendre le même numéro. Ce verrou suppose un seul processus
uvicorn. Avec plusieurs workers, il faudrait une séquence en base.

**Le moteur de calcul reste en fonctions pures.** `engine/` est déterministe et sans état. Des classes n'y
ajouteraient rien. `MoteurChiffrage` (domaine devis) est la classe qui l'utilise avec les données de la base.

## Recettes

**Ajouter une alerte.** Écrire une sous-classe de `SourceAlertes` dans `domaines/alertes/sources.py`, avec une
méthode `alertes(jour)`. L'ajouter ensuite à la liste de `service_alertes` dans `dependances.py`. Le tri par
sévérité est fait par `ServiceAlertes`.

**Ajouter une route à un domaine existant.**
1. Ajouter la méthode au service, en levant les erreurs de `socle/erreurs.py`.
2. Ajouter la requête au dépôt si elle lit la base.
3. Ajouter dans `routes.py` une fonction de quelques lignes qui appelle le service.

**Ajouter un domaine.**
1. Créer `domaines/<nom>/` avec `depots.py`, `service.py` et `routes.py`.
2. Ajouter la fabrique du service dans `dependances.py`.
3. Ajouter le routeur au tuple `ROUTES` de `main.py`.

## Tests

Les tests passent par l'API (`TestClient`) ou appellent directement les classes. Ils n'utilisent aucun monkeypatch
sur les modules de routes : les fournisseurs externes sont remplacés par injection. La commande est dans le README
du backend.
