# Copilote Ateliers Michel — Front-end

Application web React + TypeScript + Vite : CRM, devis, copilote, référentiel, comptabilité, alertes et charte graphique.

## Démarrer

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
npm run build    # vérification TypeScript + build de production
```

Node 20.12 suffit pour `dev` et `build`. Le linter (`npm run lint`, oxlint) demande Node ≥ 20.19 : la version recommandée est dans `.nvmrc` (Node 22).

## Pages

| Route | Vue |
| :--- | :--- |
| `/` | Tableau de bord CRM (KPI, pipeline des devis, notes de chantier) |
| `/pre-devis` | Liste et gestion des devis enregistrés |
| `/pre-devis/note-01` | Copilote de pré-devis depuis les notes de chantier |
| `/pre-devis/nouveau` | Création manuelle d'un pré-devis |
| `/pre-devis/vocal` | Création d'un devis depuis un mémo vocal |
| `/pre-devis/:numero` | Édition d'un devis enregistré |
| `/devis/:numero` | Document client imprimable |
| `/question` | Question au référentiel |
| `/partenariats` | Accords fournisseurs (alertes J-60/J-30/J-7) et catalogue |
| `/comptabilite` | Entrées / sorties d'argent, factures scannées |
| `/alertes` | Alertes et brief du matin |
| `/charte` | Charte graphique vivante |

## Organisation

```
src/
  styles/tokens.css      design tokens : source de vérité de la charte
  styles/*.css           base, mise en page, composants, pages
  components/            AppLayout, Logo, composants UI (Badge, Source, Tva, Card, Kpi, Alert…)
  pages/                 une page par vue
  data/types.ts          types alignés sur le modèle SQL (futur contrat d'API)
  data/demo.ts           données de démonstration (ce que l'API ne fournit pas encore)
  api/                   client de l'API, hook useApi, fusion des alertes
  lib/                   formatage fr-FR, libellés de statuts
```

## Données : API ou démo

Le client de l'API est dans `src/api/` (`client.ts` convertit les montants, renvoyés en texte par l'API, en nombres). Les données de démonstration de `src/data/demo.json` permettent notamment de continuer à afficher les informations du tableau de bord et de la comptabilité si l'API est indisponible.

| Vient de l'API | Données de démonstration dans `data/demo.json` |
| :--- | :--- |
| Catalogue, accords, calcul et gestion des devis | — |
| CRM, KPI, pipeline, notes de chantier | Suivi des devis, KPI, pipeline, notes |
| Alertes | Alertes des données sources ajoutées aux alertes API |
| Comptabilité et factures fournisseurs | Comptabilité et factures de démonstration |

Le document de devis utilise les données détaillées de l'API. L'impression du PDF est réalisée par le navigateur.

Charte graphique détaillée : [`docs/charte_graphique.md`](../docs/charte_graphique.md).
