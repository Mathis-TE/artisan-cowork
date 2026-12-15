# Évaluation du copilote : tableur dans le prompt contre graphe

Modèle : `qwen3:8b` (via LangChain) · date simulée : 2026-12-15 · généré par `python -m app.copilote.evaluer`.

| Mode | Réponses justes | Règle citée |
| :--- | ---: | ---: |
| Tableur collé dans le prompt | 6/10 | 7/10 |
| Copilote branché au graphe | 5/10 | 5/10 |

La colonne « Règle citée » compte aussi les 1 question(s) sans source attendue (comptées comme citées).

| # | Question | Piège | Tableur | Graphe |
| ---: | :--- | :--- | :--- | :--- |
| 1 | Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978. | Uw 1,40 pile sur le seuil <= 1,40 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 2 | Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ? | Delta R 0,22 alors que la règle exige strictement > 0,22 | ❌ juste · ✅ source | ❌ juste · ❌ source |
| 3 | Quelle TVA pour un dressing sur mesure dans une maison ancienne ? | logement ancien, mais l'agencement reste à 20 % | ❌ juste · ❌ source | ❌ juste · ❌ source |
| 4 | Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ? | produit éligible RGE, mais le local pro impose 20 % | ❌ juste · ❌ source | ❌ juste · ❌ source |
| 5 | Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ? | Millet est expiré ; les autres expirent le 31/12/2026 | ✅ juste · ❌ source | ✅ juste · ✅ source |
| 6 | Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ? | accord Millet inactif, fini le 30/06/2026 | ✅ juste · ✅ source | ❌ juste · ❌ source |
| 7 | Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ? | majoration de temps, pas de TVA | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 8 | Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ? | deux majorations cumulées | ✅ juste · ✅ source | ✅ juste · ❌ source |
| 9 | La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ? | la colonne s'appelle Uw mais c'est un Ud pour une porte | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 10 | Quelle TVA pour la fenêtre alu KL-AIR ? | contexte inconnu : il faut demander l'âge du logement, pas deviner | ❌ juste · ✅ source | ❌ juste · ✅ source |

## Réponses complètes

### 1. Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978.

**Tableur dans le prompt** (✅ juste · ✅ source · 11.3 s)

> La TVA applicable pour la baie alu coulissante K-Line chez les Gaudin est de **5,5 %**, car le logement est plus de 2 ans et la baie répond aux critères de performance énergétique (Uw ≤ 1,40 W/m²K), donc elle est éligible à la **réglementation RGE** (code règle : **RGE-BAIE-02**).

**Copilote + graphe** (✅ juste · ✅ source · 23.0 s · outils : regle_tva)

> La TVA applicable est de 5,5 %. 
> 
> - **Raison** : La baie alu coulissante K-Line (référence KL-BAIE-ALU-02) est éligible au taux réduit de 5,5 % car elle respecte le seuil thermique Uw ≤ 1,4 W/m²K.
> - **Contexte** : La maison est ancienne (achevée depuis plus de 2 ans), ce qui justifie l'application de la règle RGE-BAIE-02.
> - **Source** : Arrêté du 17 novembre 2020 modifié 2026, référentiel Ateliers Michel 2026.

### 2. Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ?

**Tableur dans le prompt** (❌ juste · ✅ source · 10.2 s)

> Oui, le volet roulant solaire Bubendorff (réf. VR-SOLAIRE-BUB-08) peut être passé à 5,5 %, car il répond aux critères de la règle **RGE-VOLET-04** (Delta R > 0,22 m²K/W). Cette règle permet l'application de la TVA réduite à 5,5 % pour les volets isolants.

**Copilote + graphe** (❌ juste · ❌ source · 11.0 s · outils : regle_tva)

> Le volet roulant solaire Bubendorff n'est pas référencé dans le catalogue. Veuillez vérifier la référence exacte du produit ou préciser davantage ses caractéristiques pour retrouver son éligibilité RGE et le taux de TVA applicable.

### 3. Quelle TVA pour un dressing sur mesure dans une maison ancienne ?

**Tableur dans le prompt** (❌ juste · ❌ source · 11.3 s)

> Pour un dressing sur mesure dans une maison ancienne, la TVA applicable est de **5,5%**, car il s'agit d'un **travaux de rénovation** (logement > 2 ans) et le dressing est considéré comme une **amélioration de l'habitat**. 
> 
> **Code de la règle :** RGE-FEN-01 (ou plus précisément, la TVA 5,5% est applicable via la règle RGE-FEN-01 pour les travaux de rénovation).

**Copilote + graphe** (❌ juste · ❌ source · 10.3 s · outils : regle_tva)

> Le référentiel ne contient pas de produit avec la référence « KL-DRESSING-SUR-MESURE-01 ». Vérifiez la référence ou décrivez le produit pour retrouver sa fiche dans le catalogue.

### 4. Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ?

**Tableur dans le prompt** (❌ juste · ❌ source · 7.4 s)

> La TVA applicable est de 5,5 %, car le chantier concerne un local professionnel et la fenêtre remplacée répond aux critères de l'éligibilité RGE (Uw <= 1,30 W/m²K).  
> **Code de la règle :** RGE-FEN-01.

**Copilote + graphe** (❌ juste · ❌ source · 10.3 s · outils : regle_tva)

> Le produit « fenêtre PVC Deceuninck 2 vantaux » n'est pas reconnu dans le référentiel. Veuillez préciser la référence exacte du produit ou consulter le catalogue pour obtenir la bonne référence.

### 5. Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ?

**Tableur dans le prompt** (✅ juste · ❌ source · 12.4 s)

> Les fournisseurs ayant un accord en vigueur aujourd'hui (2026-12-15) sont :
> 
> - **K-Line** : Remise négociée de **8 %**
> - **Deceuninck** : Remise négociée de **5 %**
> - **Bubendorff** : Remise négociée de **6 %**
> - **Somfy / Bubendorff** : Remise négociée de **6 %**
> 
> **Millet Portes & Fenêtres** n'a plus d'accord en vigueur.

**Copilote + graphe** (✅ juste · ✅ source · 22.4 s · outils : accords_fournisseurs)

> Les fournisseurs ayant un accord en vigueur aujourd'hui sont : Bubendorff (6 %), Deceuninck (5 %), K-Line (8 %), et Somfy / Bubendorff (6 %). Millet Portes & Fenêtres a un accord expiré.
> 
> **Justification :**
> - Les accords en vigueur sont identifiés via l'outil `accords_fournisseurs`.
> - La remise est indiquée dans la colonne `remise_pct` pour chaque fournisseur.
> - Les accords non en vigueur (comme celui de Millet Portes & Fenêtres) sont signalés avec `en_vigueur` à `false`.

### 6. Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ?

**Tableur dans le prompt** (✅ juste · ✅ source · 6.6 s)

> Non, vous n'avez plus de remise chez Millet sur la fenêtre bois mélèze. L'accord avec Millet a expiré le 2026-06-30, et il n'y a plus de remise négociée applicable.

**Copilote + graphe** (❌ juste · ❌ source · 8.5 s · outils : fiche_produit)

> Le produit "fenêtre bois mélèze" n'est pas référencé dans le catalogue. Veuillez préciser la référence exacte ou le modèle pour vérifier l'accord fournisseur.

### 7. Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ?

**Tableur dans le prompt** (✅ juste · ✅ source · 5.1 s)

> Pour un chantier au 3e étage sans ascenseur, vous majorez le temps de pose de **15 %** (code règle **MAJ-CHNT-ACCES-08**).

**Copilote + graphe** (✅ juste · ✅ source · 13.1 s · outils : majorations)

> La majoration du temps de pose est de 15 %.  
> 
> - **Raison** : Le chantier se situe au 3e étage sans ascenseur, ce qui entraîne une majoration de 15 % du temps de pose selon la règle MAJ-CHNT-ACCES-08.  
> - **Source** : Conditions Générales FFB / CAPEB.

### 8. Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ?

**Tableur dans le prompt** (✅ juste · ✅ source · 11.3 s)

> Pour la dépose totale de l'ancien dormant en hyper-centre classé ABF, vous appliquez les majorations **MAJ-CHNT-DEPOSE-07** (+25% du temps de pose) et **MAJ-CHNT-CENTRE-09** (+10% du temps de pose).  
> Code de la règle utilisée : **MAJ-CHNT-DEPOSE-07** et **MAJ-CHNT-CENTRE-09**.

**Copilote + graphe** (✅ juste · ❌ source · 17.7 s · outils : majorations)

> Les majorations à appliquer sont de 10 % pour l'hyper-centre ABF et de 25 % pour la dépose totale de l'ancien dormant. 
> 
> - **10 %** : Hyper-centre piéton ou zone protégée ABF (Réglementation Voirie & Charte ABF).
> - **25 %** : Dépose intégrale de l'ancien dormant scellé dans la maçonnerie (DTU 36.5 Mise en œuvre des fenêtres).

### 9. La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ?

**Tableur dans le prompt** (✅ juste · ✅ source · 10.7 s)

> La porte d'entrée alu K-Line Graphik (référence KL-PORTE-ALU-03) est **éligible RGE** car elle répond aux critères de la **règle RGE-PORTE-03** (Ud ≤ 1,40 W/m²K). Son **Ud** est de **1,10 W/m²K** (coefficient Coef_Uw_Thermique = 1,10).

**Copilote + graphe** (✅ juste · ✅ source · 29.0 s · outils : catalogue, fiche_produit)

> La porte d'entrée alu K-Line Graphik est éligible RGE. Son Ud est de 1.1 W/m²K.
> 
> - **Éligibilité RGE** : Elle respecte le seuil Ud ≤ 1.40 W/m²K défini par la règle RGE-PORTE-03.
> - **Ud** : La valeur thermique du produit est de 1.1 W/m²K.
> - **Source** : Données issues de la fiche produit et du référentiel RGE.

### 10. Quelle TVA pour la fenêtre alu KL-AIR ?

**Tableur dans le prompt** (❌ juste · ✅ source · 5.3 s)

> La TVA applicable pour la fenêtre alu KL-AIR est de **5,5%**, car elle correspond à une **fenêtre certifiée RGE** (règle **RGE-FEN-01**).

**Copilote + graphe** (❌ juste · ✅ source · 7.0 s · outils : regle_tva)

> La référence « KL-AIR » n'est pas trouvée dans le catalogue. Veuillez vérifier la référence du produit ou préciser davantage sa description.

