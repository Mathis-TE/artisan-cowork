# Graphe de connaissances — étape 1 : construire

Le référentiel de Bruno (`2-Referentiels-Ateliers-Michel.xlsx` : 14 produits, 9 règles, 5 accords) est chargé dans **Neo4j** par un script versionné. Le graphe tient le **référentiel**. La base SQL tient le reste : devis, chantiers et compta.

| Étape du kit | Statut |
| :--- | :--- |
| 1. Construire : concepts, relations, chargement par script | **fait** (ce document) |
| 2. Expliciter : règles cachées sous forme de relations | à faire |
| 3. Brancher : le graphe comme outil de l'API, 10 questions de Bruno | à faire |

## Ontologie chargée

```mermaid
flowchart LR
    P["Produit<br/>ref, prix, pose, coef_thermique"] -->|APPARTIENT_A| C["Categorie<br/>Fenêtres Alu, Baies Vitrées…"]
    C -->|FAIT_PARTIE_DE| F["Famille<br/>Fenêtre, Baie vitrée, Porte d'entrée, Volet, Agencement"]
    R["Regle<br/>code, type, seuil, taux_tva, mention"] -->|S_APPLIQUE_A| F
    P -->|FOURNI_PAR| Fo["Fournisseur<br/>nom, interne"]
    Fo -->|A_NEGOCIE| A["Accord<br/>actif, remise_pct, date_fin"]
```

| Nœud | Clé unique | Volume |
| :--- | :--- | ---: |
| `Produit` | `ref` | 14 |
| `Categorie` | `nom` | 7 |
| `Famille` | `nom` | 5 |
| `Fournisseur` | `nom` | 6 |
| `Accord` | `id` | 5 |
| `Regle` | `code` | 9 |

Chaque nœud porte `source_referentiel`, par exemple `2-Referentiels-Ateliers-Michel.xlsx › Regles_RGE_2026 › ligne 3`. Les produits portent aussi `source_catalogue`, et les règles `source_reglementaire`. Une réponse du copilote peut donc toujours citer sa source.

### Écarts avec l'ontologie de départ du kit

Le kit propose 9 concepts. Cette étape charge ceux qui sont décrits dans le référentiel. **Chantier, Ouvrage relevé, Devis et Commercial** viennent des notes de chantier et de la base SQL : ils seront reliés aux étapes 2 et 3.

- **Ajout d'un niveau `Famille`.** L'Excel a 7 catégories commerciales (« Fenêtres Alu », « Fenêtres PVC »…). Les règles RGE, elles, visent une famille d'ouvrage (« fenêtres »). Le lien catégorie → famille est écrit dans `backend/app/graph/ontologie.py`. Il remplace la table `CODE_REGLE_PAR_CATEGORIE` de `engine/tva.py`, qui reste à migrer à l'étape 3.
- **La règle s'applique à la famille**, et non directement à la catégorie.

## Savoir rendu explicite à cette étape

Ces liens ne figurent dans aucune cellule de l'Excel. Ils sont écrits dans [`ontologie.py`](../backend/app/graph/ontologie.py). Le chargeur **refuse** une catégorie ou une règle inconnue au lieu de deviner.

1. **Ce que mesure `Coef_Uw_Thermique` dépend de la famille** : un Uw pour les fenêtres et les baies, un Ud pour les portes, un ΔR pour les volets, rien pour l'agencement. Le produit porte donc `grandeur_thermique`. Un test vérifie que chaque règle RGE compare la même grandeur que les produits qu'elle vise.
2. **Règle → familles** :
   - `RGE-FEN-01` → Fenêtre (porte-fenêtre PVC comprise) ;
   - `RGE-BAIE-02` → Baie vitrée ;
   - `RGE-PORTE-03` → Porte d'entrée ;
   - `RGE-VOLET-04` → Volet ;
   - `TVA-RENO-STD-05` (10 %) → les 4 menuiseries extérieures, en repli quand le critère RGE n'est pas rempli ;
   - `TVA-NEUF-AGENC-06` (20 %) → Agencement.
3. **Les majorations (`MAJ-*`) ne fixent pas la TVA.** L'Excel leur donne « 5,5% », une valeur trompeuse pour un LLM. Elle est conservée brute dans `taux_tva_source`, et `taux_tva` vaut `null`.
4. **Les seuils sont lisibles par une machine.** « Ud <= 1.40 W/m²K » devient `seuil_grandeur = "Ud"`, `seuil_operateur = "<="`, `seuil_valeur = 1.4`.

## Lancer et explorer

`docker compose up -d` démarre aussi Neo4j. Le service `graph-init` charge le référentiel au premier lancement, puis s'arrête (`docker compose logs graph-init`).

- Neo4j Browser : http://localhost:7474, en choisissant « No authentication ».
- Recharger depuis l'Excel après une modification : `docker compose run --rm graph-init python -m app.graph.charger`.

En local, Neo4j tourne sans authentification et n'écoute que sur cette machine. En production (Neo4j AuraDB Free), l'API reçoit `NEO4J_URI`, `NEO4J_USER` et `NEO4J_PASSWORD` par variables d'environnement : aucun secret dans le dépôt.

### Requêtes utiles

```cypher
// Règles candidates pour un produit, avec leur source
MATCH (p:Produit {ref: 'KL-BAIE-ALU-02'})-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(:Famille)<-[:S_APPLIQUE_A]-(r:Regle)
RETURN r.code, r.taux_tva, r.seuil_texte, r.source_reglementaire;

// Fournisseurs ayant un accord actif
MATCH (f:Fournisseur)-[:A_NEGOCIE]->(a:Accord) WHERE a.actif
RETURN f.nom, a.remise_pct, a.date_fin;

// Avant-goût de l'étape 2 : quels produits respectent le seuil de leur règle RGE ?
MATCH (p:Produit)-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(:Famille)<-[:S_APPLIQUE_A]-(r:Regle {type: 'eligibilite_rge'})
RETURN p.ref, p.grandeur_thermique, p.coef_thermique, r.code, r.seuil_texte,
  CASE r.seuil_operateur WHEN '<=' THEN p.coef_thermique <= r.seuil_valeur
                         WHEN '>'  THEN p.coef_thermique >  r.seuil_valeur END AS respecte_le_seuil;
```

La dernière requête fait ressortir un cas limite réel : `VR-SOLAIRE-BUB-08` a un ΔR de 0,22, alors que `RGE-VOLET-04` exige ΔR **>** 0,22. Ce volet n'est donc pas éligible au 5,5 %.

## Limites connues et suite (étape 2)

- **La condition Sw ≥ 0,3 de `RGE-FEN-01` ne peut pas être vérifiée** : le référentiel ne donne pas le Sw des produits.
- **Les conditions de contexte ne sont pas encore des nœuds** : logement de plus ou de moins de 2 ans, local professionnel, dépose totale, étage sans ascenseur, hyper-centre ou zone ABF. L'étape 2 les ajoute (`Contexte`, `Contrainte -[:DECLENCHE]-> Regle`), avec les relations d'éligibilité calculées (`Produit -[:ELIGIBLE_A]-> Regle`).
- **`Accord.actif` reprend la colonne de l'Excel telle quelle.** Un accord n'est réellement en vigueur que si `actif` est vrai **et** que `date_fin` n'est pas dépassée : ce calcul se fait à la requête. Quatre accords expirent le 2026-12-31.
- **« Somfy / Bubendorff » est gardé comme un seul fournisseur**, comme dans l'Excel. Il a son propre accord.
- **Le référentiel existe en double**, dans SQLite (utilisé par l'API actuelle) et dans Neo4j. À l'étape 3, le graphe doit devenir la source de vérité du référentiel, pour éviter que les deux divergent.
