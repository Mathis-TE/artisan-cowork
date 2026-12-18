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

Le client de l'API est dans `src/api/` (`client.ts` convertit les montants, renvoyés en texte par l'API, en nombres). Chaque bloc de l'interface affiche un badge **« Base de données »** (API) ou **« Fichiers sources »** (lu dans `/data` par `scripts/generer_donnees_demo.py`, faute de route API).

| Vient de l'API | Lu dans les fichiers sources (`data/demo.json`, généré), faute de route backend |
| :--- | :--- |
| Catalogue produits, accords fournisseurs | Historique du suivi des devis, KPI et pipeline |
| Chiffrage du pré-devis (moteur du backend) | Notes de chantier et extraction |
| Enregistrement et validation d'un devis | Comptabilité et factures scannées |
| Alertes accords et attestations | Alertes CRM, comptabilité, planning |
| Devis enregistrés (en tête du tableau de bord) | Génération du PDF |

Charte graphique détaillée : [`docs/charte_graphique.md`](../docs/charte_graphique.md).
