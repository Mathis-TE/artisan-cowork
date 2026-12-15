# Copilote Ateliers Michel — Front-end

Application web React + TypeScript + Vite : les 5 vues du CDCF et la charte graphique « Ardoise & Chêne ».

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
| `/pre-devis` | Copilote de pré-devis (note → chiffrage tracé → validation Bruno) |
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
  data/mock.ts           données de démonstration tirées de /data et /sujet
  lib/                   formatage fr-FR, libellés de statuts, calcul de maquette
```

Les données sont des **maquettes** : elles seront remplacées par les appels à l'API back-end. `lib/calculMaquette.ts` ne sert qu'à rendre le pré-devis interactif. En production, tous les calculs de prix sont faits par le moteur déterministe du back-end (CDCF §5.1).

Charte graphique détaillée : [`docs/charte_graphique.md`](../docs/charte_graphique.md).
