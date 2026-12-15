# Graphe de connaissances des Ateliers Michel

Le référentiel de Bruno (`2-Referentiels-Ateliers-Michel.xlsx` : 14 produits, 9 règles, 5 accords) est chargé dans **Neo4j** par un script versionné. Le graphe tient le **référentiel et ses règles**. La base SQL tient le reste : devis, chantiers et compta.

| Étape du kit | Statut |
| :--- | :--- |
| 1. Construire : concepts, relations, chargement par script | **fait** |
| 2. Expliciter : règles cachées sous forme de relations | **fait** |
| 3. Brancher : le graphe comme outil de l'API, 10 questions de Bruno | **fait** : voir [copilote.md](copilote.md) |

## Ontologie

```mermaid
flowchart LR
    P["Produit<br/>ref, prix, pose,<br/>grandeur + coef_thermique"] -->|APPARTIENT_A| C["Categorie<br/>Fenêtres Alu…"]
    C -->|FAIT_PARTIE_DE| F["Famille<br/>Fenêtre, Baie vitrée, Porte d'entrée,<br/>Volet, Agencement"]
    R["Regle<br/>code, type, seuil, taux_tva,<br/>priorite, mention"] -->|S_APPLIQUE_A| F
    P -->|FOURNI_PAR| Fo["Fournisseur"]
    Fo -->|A_NEGOCIE| A["Accord<br/>actif, remise_pct, date_fin"]

    P -. "ELIGIBLE_A / NON_ELIGIBLE_A<br/>(calculé)" .-> R
    R -->|EXIGE| Ctx["Contexte<br/>logement +2 ans, -2 ans,<br/>local pro"]
    Ctx -->|IMPOSE| R
    Ct["Contrainte<br/>dépose totale, étage<br/>sans ascenseur, ABF"] -->|DECLENCHE| R
    R -->|SINON| R
```

| Nœud | Clé unique | Volume |
| :--- | :--- | ---: |
| `Produit` | `ref` | 14 |
| `Categorie` | `nom` | 7 |
| `Famille` | `nom` | 5 |
| `Fournisseur` | `nom` | 6 |
| `Accord` | `id` | 5 |
| `Regle` | `code` | 9 |
| `Contexte` | `code` | 3 |
| `Contrainte` | `code` | 3 |
| `Referentiel` | `nom` | 1 (version de l'ontologie chargée) |

Chaque nœud porte `source_referentiel`, par exemple `2-Referentiels-Ateliers-Michel.xlsx › Regles_RGE_2026 › ligne 3`. Les produits portent aussi `source_catalogue`, et les règles `source_reglementaire`. Chaque relation écrite à la main porte `origine` : `excel` si la condition figure dans la colonne `Condition_Declenchement`, `deduit` si elle a été déduite de la réglementation citée (à faire valider par Bruno).

Par rapport à l'ontologie de départ du kit :
- **Famille, Contexte et Contrainte ont été ajoutés.**
- **Chantier, Ouvrage relevé, Devis et Commercial** viennent des notes de chantier et de la base SQL. Ils seront reliés à l'étape 3.

## Étape 1 : construire

Tout le savoir que l'Excel n'écrit nulle part se trouve dans [`ontologie.py`](../backend/app/graph/ontologie.py). Le chargeur **refuse** une catégorie ou une règle inconnue au lieu de deviner.

- **Catégorie → famille.** L'Excel a 7 catégories commerciales. Les règles visent une famille d'ouvrage.
- **Ce que mesure `Coef_Uw_Thermique` dépend de la famille** : un Uw pour les fenêtres et les baies, un Ud pour les portes, un ΔR pour les volets, rien pour l'agencement. Un test vérifie que chaque règle RGE compare la même grandeur que les produits qu'elle vise.
- **Les majorations ne fixent pas la TVA.** Le « 5,5% » de l'Excel est gardé brut dans `taux_tva_source`, et `taux_tva` vaut `null`.
- **Les seuils sont lisibles par une machine** : `seuil_grandeur`, `seuil_operateur`, `seuil_valeur`.

## Étape 2 : expliciter

| Relation | Sens | Origine |
| :--- | :--- | :--- |
| `(Regle)-[:EXIGE]->(Contexte)` | RGE-FEN, RGE-BAIE, RGE-PORTE et TVA-RENO ne valent que dans un logement de plus de 2 ans | excel |
| | idem pour RGE-VOLET-04 : le 5,5 % (CGI art. 278-0 bis A) n'existe que pour un logement de plus de 2 ans | **deduit** |
| `(Contexte)-[:IMPOSE]->(Regle)` | logement neuf ou local pro → TVA-NEUF-AGENC-06 (20 %), quel que soit le produit | excel |
| `(Contrainte)-[:DECLENCHE]->(Regle)` | dépose totale → +25 %, étage sans ascenseur → +15 %, hyper-centre ou ABF → +10 % de temps de pose | excel |
| `(Regle RGE)-[:SINON]->(Regle)` | produit hors critère RGE → TVA-RENO-STD-05 (10 %) | excel |
| `(Produit)-[:ELIGIBLE_A]->(Regle)` | la mesure du produit respecte le seuil de la règle RGE de sa famille (11 produits) | **calculé** |
| `(Produit)-[:NON_ELIGIBLE_A]->(Regle)` | elle ne le respecte pas (`VR-SOLAIRE-BUB-08` : ΔR 0,22 n'est pas > 0,22) | **calculé** |

**Ordre de priorité entre les règles de TVA** (`Regle.priorite`) :

1. TVA-NEUF-AGENC-06 : le contexte ou l'agencement fixe 20 % ;
2. les règles RGE : 5,5 % si le produit est éligible ;
3. TVA-RENO-STD-05 : 10 % sinon.

**Calcul des éligibilités.** [`deriver.py`](../backend/app/graph/deriver.py) compare dans Neo4j la mesure du produit au seuil de la règle. Aucune valeur n'est écrite dans le code. À relancer si Bruno change un tarif ou un seuil : le chargeur le fait à chaque chargement. Chaque relation porte sa `justification`, et `reserves` pour les conditions invérifiables.

### Interroger le graphe

[`raisonnement.py`](../backend/app/graph/raisonnement.py) répond à « quelle TVA pour ce produit dans ce contexte ? » en suivant **uniquement** les relations du graphe, et rend le chemin suivi et les sources :

```
regle_tva(driver, "KL-FEN-ALU-01", {"logement_plus_2_ans"})  ->  RGE-FEN-01, 5,5 %
  • KL-FEN-ALU-01 : Uw = 1.3 respecte le seuil <= 1.30 W/m²K de RGE-FEN-01
  • Exige : Logement d'habitation achevé depuis plus de 2 ans
  • À vérifier : Sw >= 0.3 : le facteur solaire des produits ne figure pas dans le référentiel
  ↳ RGE-FEN-01 · CGI Art. 278-0 bis A / CITE-MaPrimeRénov 2026
  ↳ 2-Referentiels-Ateliers-Michel.xlsx › Regles_RGE_2026 › ligne 2
  ↳ 2-Referentiels-Ateliers-Michel.xlsx › Grille_Tarifs_Fournisseurs › ligne 2
```

- **Sans contexte déclaré, la réponse est `None`.** Le copilote devra demander l'âge du logement plutôt que deviner.
- **`majorations_pour(driver, {"etage_sans_ascenseur"})`** rend MAJ-CHNT-ACCES-08 (+15 %) avec sa mention et sa source.
- **Le test `test_le_graphe_tranche_comme_le_moteur`** vérifie que le graphe donne la même règle et le même taux que le moteur Python (`engine/tva.py`), pour les 14 produits et les 3 contextes.

### Requêtes Cypher utiles

```cypher
// Pourquoi ce produit est-il (ou non) au taux réduit ?
MATCH (p:Produit {ref: 'VR-SOLAIRE-BUB-08'})-[e:ELIGIBLE_A|NON_ELIGIBLE_A]->(r:Regle)
RETURN type(e), e.justification, r.source_reglementaire;

// Ce que déclenche un chantier au 3e sans ascenseur
MATCH (:Contrainte {code: 'etage_sans_ascenseur'})-[:DECLENCHE]->(r:Regle)
RETURN r.code, r.majoration_pose_pct, r.mention_obligatoire;

// Fournisseurs ayant un accord actif et encore en vigueur aujourd'hui
MATCH (f:Fournisseur)-[:A_NEGOCIE]->(a:Accord) WHERE a.actif AND a.date_fin >= date()
RETURN f.nom, a.remise_pct, a.date_fin;

// Toutes les relations déduites, à faire valider par Bruno
MATCH (a)-[x {origine: 'deduit'}]->(b) RETURN labels(a)[0], coalesce(a.code, a.nom), type(x), coalesce(b.code, b.nom);
```

## Lancer et explorer

`docker compose up -d` démarre aussi Neo4j. Le service `graph-init` charge le référentiel au premier lancement, ou quand `ontologie.VERSION` change, puis s'arrête (`docker compose logs graph-init`).

- Neo4j Browser : http://localhost:7474, en choisissant « No authentication ».
- Recharger après une modification de l'Excel : `docker compose run --rm graph-init python -m app.graph.charger`.
- Tests contre un vrai Neo4j : `docker compose exec -e NEO4J_TEST_URI=bolt://neo4j:7687 backend python -m pytest -q`. Ces tests vident puis rechargent le graphe ciblé.

En local, Neo4j tourne sans authentification et n'écoute que sur cette machine. En production (Neo4j AuraDB Free), l'API reçoit `NEO4J_URI`, `NEO4J_USER` et `NEO4J_PASSWORD` par variables d'environnement : aucun secret dans le dépôt.

## Limites connues

- **La condition Sw ≥ 0,3 de `RGE-FEN-01` ne peut pas être vérifiée** : le référentiel ne donne pas le Sw des produits. Elle apparaît comme une réserve « À vérifier » dans chaque réponse concernée.
- **`EXIGE` sur `RGE-VOLET-04` est une déduction, pas une donnée de l'Excel.** Elle est marquée `origine: 'deduit'` et doit être validée par Bruno.
- **Le contexte se résume à trois cas** : logement de plus de 2 ans, de moins de 2 ans, local pro. Les cas mixtes (local pro avec partie habitation) ne sont pas modélisés.
- **`Accord.actif` reprend la colonne de l'Excel telle quelle.** Il faut aussi tester `date_fin` dans la requête. Quatre accords expirent le 2026-12-31.
- **« Somfy / Bubendorff » est gardé comme un seul fournisseur**, comme dans l'Excel.
- **Le référentiel existe en double**, dans SQLite et dans Neo4j. Le copilote interroge le graphe, mais le pré-devis utilise encore le moteur Python. Le test de parité garantit que les deux tranchent pareil ; à terme, le graphe doit devenir la seule source du référentiel.
