# Charte graphique — Copilote Ateliers Michel

> Version 2 · décembre 2026 : couleurs et polices reprises du site [lesateliersmichel.fr](https://www.lesateliersmichel.fr/portail-et-cloture/) (la v1 « Ardoise & Chêne » est remplacée)
> Source de vérité technique : [`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css)
> Version vivante, avec les composants réels : page **Charte graphique** de l'application (`/charte`).

---

## 1. Intention

Le Copilote est un **outil d'atelier, pas un logiciel de bureau**. Bruno l'utilise le soir, après une journée de chantier, pour chiffrer des devis. L'interface doit donc être :

| Principe | Ce que ça veut dire à l'écran |
| :--- | :--- |
| **Traçable** | Chaque chiffre (prix, TVA, majoration) affiche sa source dans une *puce de source* : code règle, référence catalogue, fichier. Exigence CDCF §5.2. |
| **Bruno décide** | Les actions irréversibles (générer le PDF, envoyer au client) restent **verrouillées** tant que la validation humaine n'a pas eu lieu. Garde-fou CDCF §1.2. |
| **Calme** | Fond gris clair, une seule couleur d'accent (l'orange du site). Les couleurs vives sont réservées aux statuts et aux alertes. |

L'identité reprend celle du site de l'entreprise : le **noir** `#222221` (titres, navigation, boutons), l'**orange** `#F26100` (la marque), le texte **ardoise** `#414B5A` et le **gris** `#F0F0F0` (fonds). Les noms de variables `ardoise`, `chene` et `papier` sont conservés dans `tokens.css` pour ne pas toucher aux composants : `chene` désigne désormais l'orange, `papier` les gris.

---

## 2. Logo

- **Symbole** : une fenêtre à deux vantaux (dormant, montant central, traverse et poignées) sur un carré orange aux coins arrondis, traverse noire.
- **Logotype** : « Ateliers Michel » en Raleway gras, surmonté du descripteur « COPILOTE » en Open Sans capitales espacées.
- **Zone de protection** : la moitié de la largeur du symbole tout autour.
- **Taille minimale** : 24 px de côté pour le symbole.
- **Fonds autorisés** : papier (`papier-100`) ou ardoise (`ardoise-900`). Jamais sur une photo ni sur un fond coloré sémantique.
- Fichiers : [`frontend/public/favicon.svg`](../frontend/public/favicon.svg), composant [`Logo.tsx`](../frontend/src/components/Logo.tsx).

---

## 3. Couleurs

### 3.1 Palette primitive

| Famille | Rôle | Nuances clés |
| :--- | :--- | :--- |
| **Noir & ardoise** (`ardoise-*`) | Texte, navigation, boutons | `950 #161615` · `900 #222221` (noir du site) · `800 #333A45` · `700 #414B5A` (texte du site) · `600 #5C6573` · `500 #7D8590` · `400 #A0A6AE` · `300 #C3C7CC` · `200 #E0E2E5` |
| **Orange** (`chene-*`) | Marque, accents, liens | `700 #9E3F00` · `600 #C24E00` · `500 #F26100` (orange du site) · `300 #FF8A3D` · `100 #FCD9C0` · `50 #FEF0E6` |
| **Gris** (`papier-*`) | Fonds, surfaces | `0 #FFFFFF` · `50 #FAFAFA` · `100 #F0F0F0` (gris du site) · `200 #EAEAEA` · `300 #DCDCDC` |

### 3.2 Couleurs sémantiques (statuts métier)

| Token | Hex | Signification | Exemples |
| :--- | :--- | :--- | :--- |
| `sauge-600` | `#3D7550` | Succès, conforme | Devis signé, facture payée, TVA 5,5 % RGE |
| `ocre-600` | `#95610F` | Attention, à traiter | Relancé, échéance J-30, avoir attendu |
| `brique-600` | `#A8362A` | Critique, bloquant | Perdu, accord expiré, TVA 5,5 % sans attestation |
| `loire-600` | `#2F6690` | Information | Envoyé, TVA 10 %, note à analyser |

Chaque couleur sémantique existe aussi en version douce (`-50`) pour les fonds de badges et d'alertes. **Une couleur de statut est toujours accompagnée d'un libellé ou d'une icône** : jamais la couleur seule.

### 3.3 Couleurs des graphiques

Ordre fixe, jamais réutilisé pour un statut : `viz-1 #C24E00` (orange) · `viz-2 #2F78B4` (bleu Loire vif) · `viz-3 #6E9A2E` (vert vigne).
Contraste ≥ 3:1 sur blanc. La séparation daltonisme (ΔE ≥ 9,5) avait été validée par script avec l'ancien `viz-1` chêne : à revérifier avec l'orange. Tout graphique propose aussi une **vue tableau**.

### 3.4 Règles de contraste (WCAG 2.1 AA)

| Combinaison | Ratio | Usage |
| :--- | :--- | :--- |
| `ardoise-900` sur `papier-100` | 14,0:1 | Texte courant |
| `ardoise-600` sur `papier-100` | 5,2:1 | Texte secondaire |
| blanc sur `ardoise-900` | 15,9:1 | Boutons primaires (noirs en pilule, comme sur le site) |
| blanc sur `chene-700` | 6,6:1 | Survol des boutons primaires |
| `chene-600` sur blanc | 4,8:1 | Liens, texte orange |
| `chene-500` sur `ardoise-900` | 4,9:1 | Accent dans la navigation |
| `chene-500` sur blanc | 3,2:1 | **Interdit pour du petit texte** : filets, icônes, décor uniquement |
| `ardoise-500` sur blanc | 3,7:1 | Placeholders et éléments désactivés uniquement |

---

## 4. Typographie

| Police | Rôle | Pourquoi |
| :--- | :--- | :--- |
| **Raleway** (variable) | Titres de page, chiffres KPI, total TTC, titres du devis | Police des titres du site des Ateliers Michel. |
| **Open Sans** (variable) | Toute l'interface et le corps du devis | Police du texte courant du site. |
| **IBM Plex Mono** | Codes règles (`RGE-FEN-01`), références (`KL-BAIE-ALU-02`), n° de devis et factures | Distingue au premier coup d'œil ce qui est un identifiant traçable. |

Polices auto-hébergées via `@fontsource` : aucune dépendance à un CDN, l'application fonctionne hors ligne dans Docker.

### Échelle

| Token | Taille | Usage |
| :--- | :--- | :--- |
| `--text-2xl` | 40 px | Chiffres KPI (Raleway) |
| `--text-xl` | 30 px | Titre de page (Raleway) |
| `--text-lg` | 22 px | Sous-titre, total TTC (Raleway) |
| `--text-md` | 17 px | Titre de carte |
| `--text-base` | 15 px | Corps de texte |
| `--text-sm` | 13 px | Tableaux, libellés |
| `--text-xs` | 12 px | Légendes, badges |

Montants : toujours en chiffres tabulaires (classe `.num`), format français (`4 785,88 €`), alignés à droite dans les tableaux.

---

## 5. Espacements, formes, élévation

- **Grille de 4 px** : `space-1` (4) · `2` (8) · `3` (12) · `4` (16) · `5` (20) · `6` (24) · `8` (32) · `10` (40) · `12` (48).
- **Rayons** : `radius-sm` 4 px (badges, puces) · `radius-md` 8 px (boutons, champs) · `radius-lg` 12 px (cartes).
- **Ombres** : très légères (`shadow-sm` sur les cartes). La hiérarchie passe par les bordures papier et le fond, pas par l'ombre.
- **Mouvement** : 120 à 200 ms, courbe `ease-out`. Désactivé si l'utilisateur a choisi `prefers-reduced-motion`.

---

## 6. Composants

| Composant | Règle |
| :--- | :--- |
| **Bouton primaire** (noir, en pilule) | Un seul par zone. À l'état désactivé, il matérialise le garde-fou « validation Bruno ». |
| **Bouton secondaire** (blanc bordé) | Actions courantes. |
| **Bouton discret** | Navigation secondaire (« Tout voir »). |
| **Badge de statut** | Pastille + libellé, couleur sémantique. Statuts de devis normalisés : Brouillon, À refaire, Envoyé, En attente, Relancé (n×), Signé, Perdu. |
| **Étiquette TVA** | Code couleur constant : 5,5 % sauge · 10 % Loire · 20 % ardoise. |
| **Puce de source** ★ | *Élément signature.* Bordure pointillée, police mono, icône lien. Version orange pour une règle métier (`RGE-BAIE-02`), neutre pour un fichier ou une référence. |
| **Alerte** | Barre latérale colorée + icône + titre + détail. Critique = bloque l'envoi. |
| **Carte KPI** | Libellé (Open Sans) → chiffre (Raleway 40 px) → note de calcul ou source. |
| **Bloc de validation** | Cadre pointillé orange avec liste de contrôles ; passe en vert plein une fois validé. |

---

## 7. Mise en page

- Navigation latérale ardoise (248 px), contenu sur fond papier, largeur max 1 360 px.
- 5 vues principales (CDCF §5.1) : Tableau de bord · Pré-devis · Référentiel & partenaires · Comptabilité · Alertes & brief du matin.
- Responsive : sous 1 200 px les grilles passent en une colonne ; sous 900 px la navigation devient une barre horizontale.

---

## 8. Ton rédactionnel

- On vouvoie Bruno, phrases courtes, vocabulaire du métier (*dépose*, *dormant*, *pose*, *attestation*).
- Les alertes disent **ce qui se passe** puis **quoi faire** : « Accord Millet expiré » → bouton « Renégocier ».
- Jamais de jargon technique (« LLM », « NER ») dans l'interface : on parle de ce que « le copilote a compris ».
