# Charte graphique « Ardoise & Chêne » — Copilote Ateliers Michel

> Version 1 · décembre 2026
> Source de vérité technique : [`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css)
> Version vivante, avec les composants réels : page **Charte graphique** de l'application (`/charte`).

---

## 1. Intention

Le Copilote est un **outil d'atelier, pas un logiciel de bureau**. Bruno l'utilise le soir, après une journée de chantier, pour chiffrer des devis. L'interface doit donc être :

| Principe | Ce que ça veut dire à l'écran |
| :--- | :--- |
| **Traçable** | Chaque chiffre (prix, TVA, majoration) affiche sa source dans une *puce de source* : code règle, référence catalogue, fichier. Exigence CDCF §5.2. |
| **Bruno décide** | Les actions irréversibles (générer le PDF, envoyer au client) restent **verrouillées** tant que la validation humaine n'a pas eu lieu. Garde-fou CDCF §1.2. |
| **Calme** | Fond papier chaud, une seule couleur d'accent (le chêne). Les couleurs vives sont réservées aux statuts et aux alertes. |

L'identité s'appuie sur trois matières liées à l'entreprise : l'**ardoise** d'Angers (structure, texte), le **chêne** (le métier de menuisier, la marque) et le **papier** (le devis imprimé).

---

## 2. Logo

- **Symbole** : une fenêtre à deux vantaux (dormant, montant central, traverse et poignées) sur un carré chêne aux coins arrondis.
- **Logotype** : « Ateliers Michel » en Fraunces semi-gras, surmonté du descripteur « COPILOTE » en Inter Tight capitales espacées.
- **Zone de protection** : la moitié de la largeur du symbole tout autour.
- **Taille minimale** : 24 px de côté pour le symbole.
- **Fonds autorisés** : papier (`papier-100`) ou ardoise (`ardoise-900`). Jamais sur une photo ni sur un fond coloré sémantique.
- Fichiers : [`frontend/public/favicon.svg`](../frontend/public/favicon.svg), composant [`Logo.tsx`](../frontend/src/components/Logo.tsx).

---

## 3. Couleurs

### 3.1 Palette primitive

| Famille | Rôle | Nuances clés |
| :--- | :--- | :--- |
| **Ardoise** | Texte, navigation, structure | `950 #151D21` · `900 #1F2A30` · `800 #2C3940` · `700 #3E4D55` · `600 #56666E` · `500 #74838A` · `400 #9AA6AB` · `300 #C3CBCE` · `200 #DDE2E4` |
| **Chêne** | Marque, actions | `700 #7B4519` · `600 #9A5A22` · `500 #B8712F` · `300 #DDA56C` · `100 #F4DFC6` · `50 #FBF2E8` |
| **Papier** | Fonds, surfaces | `0 #FFFFFF` · `50 #FBF9F6` · `100 #F5F1EA` · `200 #ECE6DC` · `300 #DED6C8` |

### 3.2 Couleurs sémantiques (statuts métier)

| Token | Hex | Signification | Exemples |
| :--- | :--- | :--- | :--- |
| `sauge-600` | `#3D7550` | Succès, conforme | Devis signé, facture payée, TVA 5,5 % RGE |
| `ocre-600` | `#95610F` | Attention, à traiter | Relancé, échéance J-30, avoir attendu |
| `brique-600` | `#A8362A` | Critique, bloquant | Perdu, accord expiré, TVA 5,5 % sans attestation |
| `loire-600` | `#2F6690` | Information | Envoyé, TVA 10 %, note à analyser |

Chaque couleur sémantique existe aussi en version douce (`-50`) pour les fonds de badges et d'alertes. **Une couleur de statut est toujours accompagnée d'un libellé ou d'une icône** : jamais la couleur seule.

### 3.3 Couleurs des graphiques

Ordre fixe, jamais réutilisé pour un statut : `viz-1 #B8712F` (chêne) · `viz-2 #2F78B4` (bleu Loire vif) · `viz-3 #6E9A2E` (vert vigne).
Palette validée par script : séparation daltonisme ΔE ≥ 9,5 entre séries voisines, contraste ≥ 3:1 sur blanc. Tout graphique propose aussi une **vue tableau**.

### 3.4 Règles de contraste (WCAG 2.1 AA)

| Combinaison | Ratio | Usage |
| :--- | :--- | :--- |
| `ardoise-900` sur `papier-100` | 13,0:1 | Texte courant |
| `ardoise-600` sur `papier-100` | 5,3:1 | Texte secondaire |
| blanc sur `chene-600` | 5,4:1 | Boutons primaires |
| `chene-300` sur `ardoise-900` | 6,7:1 | Accent dans la navigation |
| `chene-500` sur blanc | 3,9:1 | **Interdit pour du texte** : icônes et décor uniquement |
| `ardoise-500` sur blanc | 3,9:1 | Placeholders et éléments désactivés uniquement |

---

## 4. Typographie

| Police | Rôle | Pourquoi |
| :--- | :--- | :--- |
| **Fraunces** (variable) | Titres de page, chiffres KPI, total TTC | Serif à empattements doux, chaleureux, qui évoque l'artisanat sans faire « vieux ». |
| **Inter Tight** (variable) | Toute l'interface | Compacte, très lisible dans les tableaux denses, chiffres tabulaires. |
| **IBM Plex Mono** | Codes règles (`RGE-FEN-01`), références (`KL-BAIE-ALU-02`), n° de devis et factures | Distingue au premier coup d'œil ce qui est un identifiant traçable. |

Polices auto-hébergées via `@fontsource` : aucune dépendance à un CDN, l'application fonctionne hors ligne dans Docker.

### Échelle

| Token | Taille | Usage |
| :--- | :--- | :--- |
| `--text-2xl` | 40 px | Chiffres KPI (Fraunces) |
| `--text-xl` | 30 px | Titre de page (Fraunces) |
| `--text-lg` | 22 px | Sous-titre, total TTC (Fraunces) |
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
| **Bouton primaire** (chêne) | Un seul par zone. À l'état désactivé, il matérialise le garde-fou « validation Bruno ». |
| **Bouton secondaire** (blanc bordé) | Actions courantes. |
| **Bouton discret** | Navigation secondaire (« Tout voir »). |
| **Badge de statut** | Pastille + libellé, couleur sémantique. Statuts de devis normalisés : Brouillon, À refaire, Envoyé, En attente, Relancé (n×), Signé, Perdu. |
| **Étiquette TVA** | Code couleur constant : 5,5 % sauge · 10 % Loire · 20 % ardoise. |
| **Puce de source** ★ | *Élément signature.* Bordure pointillée, police mono, icône lien. Version chêne pour une règle métier (`RGE-BAIE-02`), neutre pour un fichier ou une référence. |
| **Alerte** | Barre latérale colorée + icône + titre + détail. Critique = bloque l'envoi. |
| **Carte KPI** | Libellé (Inter Tight) → chiffre (Fraunces 40 px) → note de calcul ou source. |
| **Bloc de validation** | Cadre pointillé chêne avec liste de contrôles ; passe en vert plein une fois validé. |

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
