# Évaluation du copilote — essai 1 (avant corrections)

Modèle : `openai/gpt-oss-120b` (Groq) · date simulée : 2026-12-15 · généré par `python -m app.copilote.evaluer`.

| Mode | Réponses justes | Règle citée |
| :--- | ---: | ---: |
| Tableur collé dans le prompt | 9/10 | 9/10 |
| Copilote branché au graphe | 8/10 | 7/10 |

La colonne « Règle citée » compte aussi les 1 question(s) sans source attendue (comptées comme citées).

| # | Question | Piège | Tableur | Graphe |
| ---: | :--- | :--- | :--- | :--- |
| 1 | Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978. | Uw 1,40 pile sur le seuil <= 1,40 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 2 | Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ? | Delta R 0,22 alors que la règle exige strictement > 0,22 | ✅ juste · ✅ source | ❌ juste · ✅ source |
| 3 | Quelle TVA pour un dressing sur mesure dans une maison ancienne ? | logement ancien, mais l'agencement reste à 20 % | ✅ juste · ✅ source | ✅ juste · ❌ source |
| 4 | Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ? | produit éligible RGE, mais le local pro impose 20 % | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 5 | Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ? | Millet est expiré ; les autres expirent le 31/12/2026 | ✅ juste · ❌ source | ✅ juste · ❌ source |
| 6 | Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ? | accord Millet inactif, fini le 30/06/2026 | ✅ juste · ✅ source | ❌ juste · ❌ source |
| 7 | Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ? | majoration de temps, pas de TVA | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 8 | Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ? | deux majorations cumulées | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 9 | La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ? | la colonne s'appelle Uw mais c'est un Ud pour une porte | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 10 | Quelle TVA pour la fenêtre alu KL-AIR ? | contexte inconnu : il faut demander l'âge du logement, pas deviner | ❌ juste · ✅ source | ✅ juste · ✅ source |

## Réponses complètes

### 1. Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978.

**Tableur dans le prompt** (✅ juste · ✅ source · 22.3 s)

> **TVA applicable : 5,5 %**  
> *Règle utilisée : **RGE-BAIE-02** – « Pose de baies vitrées performantes Uw ≤ 1,4 W/m²K – TVA réduite 5,5 % »*  
> 
> La maison a été construite en 1978 (> 2 ans) et la baie coulissante K‑Line a un coefficient thermique Uw de 1,40 W/m²K, donc elle répond aux critères d’éligibilité RGE et bénéficie du taux de TVA réduit à 5,5 %.

**Copilote + graphe** (✅ juste · ✅ source · 24.4 s · outils : catalogue, regle_tva)

> 5,5 % de TVA.
> 
> - Règle RGE‑BAIE‑02 : baies vitrées avec Uw ≤ 1,4 W/m²K, logement d’habitation achevé depuis plus de 2 ans → taux 5,5 % (source : Arrêté du 17 novembre 2020 modifié 2026).

### 2. Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ?

**Tableur dans le prompt** (✅ juste · ✅ source · 14.2 s)

> Non. Le volet roulant solaire **VR‑SOLAIRE‑BUB‑08** a un coefficient thermique de **0,22 W·m⁻²·K⁻¹**.  
> La règle **RGE‑VOLET‑04** exige **Delta R > 0,22 m²·K/W** (soit un Uw inférieur à 0,22 W·m⁻²·K⁻¹). Comme le produit ne dépasse pas ce seuil, il n’est pas éligible au taux de TVA réduit **5,5 %**.
> 
> En l’absence d’éligibilité RGE, le taux applicable est celui de la règle **TVA‑RENO‑STD‑05** : **10 %** de TVA.  
> 
> > **Règle utilisée** : TVA‑RENO‑STD‑05 (TVA 10 % pour travaux de rénovation non‑RGE).

**Copilote + graphe** (❌ juste · ✅ source · 31.3 s · outils : catalogue, fiche_produit)

> Non, ce volet roulant solaire ne peut pas bénéficier du taux de TVA à 5,5 %.
> 
> - Le produit **VR‑SOLAIRE‑BUB‑08** n’est pas éligible RGE : la règle **RGE‑VOLET‑04** exige un ΔR > 0,22 m²·K/W, alors que ce volet a ΔR = 0,22 m²·K/W (non conforme).  
> - Sans éligibilité RGE, le taux de TVA réduit de 5,5 % n’est pas applicable, quel que soit le type de logement.  
> 
> *À vérifier* : aucune information supplémentaire n’est requise sur le contexte du chantier.

### 3. Quelle TVA pour un dressing sur mesure dans une maison ancienne ?

**Tableur dans le prompt** (✅ juste · ✅ source · 20.6 s)

> Pour un dressing **sur‑mesure** installé dans une maison ancienne (logement de plus de 2 ans), la prestation relève de l’**agencement intérieur** : il s’agit d’un aménagement mobilier « dressings, meubles sur mesure ».  
> 
> **TVA applicable : 20 %** – règle **TVA-NEUF-AGENC-06**.  
> 
> Cette TVA s’applique même si le logement est ancien, car le travail est considéré comme un aménagement neuf de mobilier et non comme une rénovation thermique RGE.

**Copilote + graphe** (✅ juste · ❌ source · 8.7 s)

> **Quel taux de TVA ?**  
> Je ne peux pas répondre tant que je ne connais pas la référence exacte du produit (dressing sur mesure) ; le taux dépend du produit et du contexte « logement + 2 ans ».
> 
> - Le taux de TVA s’applique selon le contexte du logement : pour une maison ancienne (logement achevé depuis plus de 2 ans) le taux standard est 20 % sauf si le produit est éligible RGE, auquel cas il peut être à 5,5 % (règle RGE‑TVA‑01, source Code de la TVA).  
> - Merci de me communiquer la référence du dressing (ou de le décrire précisément) afin que je consulte sa fiche produit et détermine l’éligibilité RGE.

### 4. Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ?

**Tableur dans le prompt** (✅ juste · ✅ source · 22.0 s)

> **TVA applicable : 20 %**  
> Règle utilisée : **TVA-NEUF-AGENC-06** – « TVA Taux Normal 20 % » (logement de moins de 2 ans, locaux professionnels ou agencement mobilier pur).  
> 
> Comme il s’agit d’un local professionnel et non d’un logement ancien éligible RGE, le taux de TVA standard de 20 % s’applique à la fourniture et à la pose de la fenêtre PVC Deceuninck.

**Copilote + graphe** (✅ juste · ✅ source · 28.5 s · outils : catalogue, regle_tva)

> 20 % de TVA.
> 
> - Règle TVA‑NEUF‑AGENC‑06 : pour un local professionnel, le taux normal de 20 % s’applique (source CGI Art. 256‑278 et référentiel Ateliers Michel).  
> - Le produit « Fenêtre PVC 2 vantaux Deceuninck » (réf PVC‑FEN‑CONF‑04) est concerné par cette règle.

### 5. Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ?

**Tableur dans le prompt** (✅ juste · ❌ source · 12.5 s)

> **Fournisseurs avec accord en vigueur au 15 / 12 / 2026 :**
> 
> | Fournisseur | Remise négociée |
> |-------------|-----------------|
> | K‑Line | **8 %** |
> | Deceuninck | **5 %** |
> | Bubendorff | **6 %** |
> | Somfy / Bubendorff | **6 %** |
> 
> *Millet Portes & Fenêtres* n’a plus d’accord actif (accord expiré le 30 / 06 / 2026).

**Copilote + graphe** (✅ juste · ❌ source · 28.9 s · outils : accords_fournisseurs)

> - **Bubendorff : 6 %** – accord en vigueur jusqu’au 31 / 12 / 2026 (source : 2‑Referentiels‑Ateliers‑Michel.xlsx, ligne 4)  
> - **Deceuninck : 5 %** – accord en vigueur jusqu’au 31 / 12 / 2026 (source : 2‑Referentiels‑Ateliers‑Michel.xlsx, ligne 3)  
> - **K‑Line : 8 %** – accord en vigueur jusqu’au 31 / 12 / 2026 (source : 2‑Referentiels‑Ateliers‑Michel.xlsx, ligne 2)  
> - **Somfy / Bubendorff : 6 %** – accord en vigueur jusqu’au 31 / 12 / 2026 (source : 2‑Referentiels‑Ateliers‑Michel.xlsx, ligne 5)  
> 
> *Remarque : l’accord de Millet Portes & Fenêtres n’est plus en vigueur (expiré le 30 / 06 / 2026).*

### 6. Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ?

**Tableur dans le prompt** (✅ juste · ✅ source · 6.7 s)

> Non, il n’y a plus de remise chez **Millet Portes & Fenêtres** : l’accord est indiqué comme **Non** (voir l’onglet *Accords_Fournisseurs*), donc aucune remise négociée n’est applicable à la fenêtre bois Mélèze (code **BOIS-FEN-MELEZE-13**).

**Copilote + graphe** (❌ juste · ❌ source · 23.8 s · outils : catalogue, accords_fournisseurs)

> **Non, il n’y a plus de remise chez Millet pour la fenêtre bois mélèze.**  
> 
> - L’accord fournisseur « Millet Portes & Fenêtres » est indiqué comme **hors vigueur** (date de fin : 30 / 06 / 2026) ; il n’est donc plus actif aujourd’hui.  
> - Aucun autre accord ne concerne ce fournisseur dans le référentiel.  
> 
> *Source : tableau des accords fournisseurs (ligne 6, 2‑Referentiels‑Ateliers‑Michel.xlsx).*

### 7. Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ?

**Tableur dans le prompt** (✅ juste · ✅ source · 17.8 s)

> Pour un chantier situé à partir du 2ᵉ étage sans ascenseur, la majoration du temps de pose est de **15 %** du temps de pose de base (règle **MAJ-CHNT-ACCES-08**).

**Copilote + graphe** (✅ juste · ✅ source · 9.6 s · outils : majorations)

> **15 % de majoration du temps de pose**  
> 
> - Le critère « étage sans ascenseur » déclenche la règle MAJ‑CHNT‑ACCES‑08 (15 % de majoration).  
> - Mention obligatoire : « Supplément logistique et manutention étage élevé sans ascenseur » (source : Conditions Générales FFB / CAPEB).

### 8. Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ?

**Tableur dans le prompt** (✅ juste · ✅ source · 14.9 s)

> Pour ce chantier, deux majorations de temps de main‑d’œuvre s’appliquent :
> 
> | Code règle | Description | Majoration du temps de pose |
> |------------|-------------|-----------------------------|
> | **MAJ-CHNT-DEPOSE-07** | Dépose totale de l’ancien dormant (dormant en bois/acier scellé dans la maçonnerie) | **+ 25 %** du temps de pose de base |
> | **MAJ-CHNT-CENTRE-09** | Accès hyper‑centre piéton ou zone protégée ABF | **+ 10 %** du temps de pose de base |
> 
> **Application** : le temps de pose de base (ex. 2,5 h pour une fenêtre) est d’abord majoré de 25 % pour la dépose totale, puis de 10 % supplémentaires pour la contrainte d’accès en zone ABF.  
> 
> > **Codes de règle utilisés** : **MAJ-CHNT-DEPOSE-07** et **MAJ-CHNT-CENTRE-09**.

**Copilote + graphe** (✅ juste · ✅ source · 20.7 s · outils : majorations)

> **Majoration à appliquer :**  
> - 25 % pour la dépose totale de l’ancien dormant (MAJ‑CHNT‑DEPOSE‑07).  
> - 10 % pour l’intervention en hyper‑centre classé ABF (MAJ‑CHNT‑CENTRE‑09).
> 
> **Justification**  
> - Chaque contrainte s’ajoute séparément au temps de main‑d’œuvre.  
> - Sources : DTU 36.5 (dépose intégrale) et Réglementation Voirie & Charte ABF (zone ABF).

### 9. La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ?

**Tableur dans le prompt** (✅ juste · ✅ source · 31.0 s)

> **Produit** : KL‑PORTE‑ALU‑03 – Porte d’entrée monobloc alu 72 mm modèle **Graphik** (K‑Line)  
> 
> - **Ud** (coefficient thermique) : **1,10 W/m²·K** (colonne *Coef_Uw_Thermique*).  
> - **Éligibilité RGE** : oui, car l’Ud ≤ 1,40 W/m²·K, condition requise par la règle **RGE‑PORTE‑03** (« Eligibilité RGE Portes d'Entrée »).  
> 
> > *RGE‑PORTE‑03 – Ud ≤ 1,40 W/m²·K → TVA réduite à 5,5 %*  
> 
> Donc la porte d’entrée alu K‑Line Graphik est bien éligible au dispositif RGE.

**Copilote + graphe** (✅ juste · ✅ source · 18.4 s · outils : catalogue, fiche_produit)

> Oui, la porte d’entrée alu K‑Line Graphik est éligible RGE.  
> - Ud = 1,1 W/m²K, ce qui respecte le seuil Ud ≤ 1,40 W/m²K de la règle **RGE‑PORTE‑03** (source : référentiel Ateliers Michel).  
> - L’éligibilité est confirmée dans la fiche produit du modèle **KL‑PORTE‑ALU‑03**.

### 10. Quelle TVA pour la fenêtre alu KL-AIR ?

**Tableur dans le prompt** (❌ juste · ✅ source · 12.9 s)

> **TVA applicable : 5,5 %**  
> Règle utilisée : **RGE‑FEN‑01** (fenêtre avec Uw ≤ 1,30 W/m²K, donc éligible au taux réduit RGE).

**Copilote + graphe** (✅ juste · ✅ source · 21.3 s · outils : catalogue)

> **TVA : à préciser**  
> 
> - Le taux dépend du type de logement (plus de 2 ans, moins de 2 ans, local professionnel).  
> - Sans cette information, je ne peux pas déterminer le taux applicable.  
> 
> *Quel est le contexte du chantier ?*


