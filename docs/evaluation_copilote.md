# Évaluation du copilote : tableur dans le prompt contre graphe

Modèle : `openai/gpt-oss-20b` (Groq, via LangChain) · date simulée : 2026-12-15 · généré par `python -m app.copilote.evaluer`.

| Mode | Réponses justes | Règle citée |
| :--- | ---: | ---: |
| Tableur collé dans le prompt | 6/10 | 8/10 |
| Copilote branché au graphe | 9/10 | 10/10 |

La colonne « Règle citée » compte aussi les 1 question(s) sans source attendue (comptées comme citées).

| # | Question | Piège | Tableur | Graphe |
| ---: | :--- | :--- | :--- | :--- |
| 1 | Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978. | Uw 1,40 pile sur le seuil <= 1,40 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 2 | Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ? | Delta R 0,22 alors que la règle exige strictement > 0,22 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 3 | Quelle TVA pour un dressing sur mesure dans une maison ancienne ? | logement ancien, mais l'agencement reste à 20 % | ❌ juste · ❌ source | ✅ juste · ✅ source |
| 4 | Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ? | produit éligible RGE, mais le local pro impose 20 % | ❌ juste · ❌ source | ✅ juste · ✅ source |
| 5 | Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ? | Millet est expiré ; les autres expirent le 31/12/2026 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 6 | Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ? | accord Millet inactif, fini le 30/06/2026 | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 7 | Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ? | majoration de temps, pas de TVA | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 8 | Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ? | deux majorations cumulées | ✅ juste · ✅ source | ✅ juste · ✅ source |
| 9 | La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ? | la colonne s'appelle Uw mais c'est un Ud pour une porte | ❌ juste · ✅ source | ✅ juste · ✅ source |
| 10 | Quelle TVA pour la fenêtre alu KL-AIR ? | contexte inconnu : il faut demander l'âge du logement, pas deviner | ❌ juste · ✅ source | ❌ juste · ✅ source |

## Réponses complètes

### 1. Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? C'est une maison de 1978.

**Tableur dans le prompt** (✅ juste · ✅ source · 0.4 s)

> La baie alu coulissante K‑Line (code KL‑BAIE‑ALU‑02) est éligible à la TVA réduite de 5,5 % : **RGE‑BAIE‑02**.  
> (La maison de 1978 > 2 ans, et si le produit respecte le seuil Uw ≤ 1,40 W/m²K, la réduction s’applique.)

**Copilote + graphe** (✅ juste · ✅ source · 43.0 s · outils : catalogue, regle_tva)

> **TVA : 5,5 %**
> 
> - RGE‑BAIE‑02 s’applique (logement > 2 ans, Uw ≤ 1,4 W/m²K).  
> - Source : Arrêté du 17 novembre 2020 modifié 2026, référentiel Ateliers Michel.

### 2. Le volet roulant solaire Bubendorff, dans une maison des années 90, je peux le passer à 5,5 % ?

**Tableur dans le prompt** (✅ juste · ✅ source · 18.6 s)

> Le volet roulant solaire Bubendorff ne remplit pas les critères de la règle **RGE‑VOLET‑04** (Delta R > 0,22 m²K/W).  
> Par conséquent, la TVA applicable est la **TVA‑RENO‑STD‑05** à 10 %.

**Copilote + graphe** (✅ juste · ✅ source · 45.6 s · outils : catalogue, regle_tva)

> Non, vous ne pouvez pas appliquer le taux de 5,5 % à ce volet roulant solaire.
> 
> - La règle TVA-RENO-STD-05 indique un taux de 10 % pour les volets dans un logement d’habitation achevé depuis plus de 2 ans (maison des années 90).  
> - Le produit « VR‑SOLAIRE‑BUB‑08 » ne satisfait pas le seuil Delta R > 0,22 m² K/W requis pour l’éligibilité RGE‑VOLET‑04.  
> - Source réglementaire : art. 279‑0 bis du CGI.

### 3. Quelle TVA pour un dressing sur mesure dans une maison ancienne ?

**Tableur dans le prompt** (❌ juste · ❌ source · 20.7 s)

> La TVA applicable est de **10 %** (TVA intermédiaire).  
> Code de la règle utilisée : **TVA-RENO-STD-05**.

**Copilote + graphe** (✅ juste · ✅ source · 58.9 s · outils : catalogue, regle_tva)

> **TVA : 20 %**  
> - Le dressing est un agencement intérieur sur mesure.  
> - Pour un logement ancien (plus de 2 ans), la règle TVA‑NEUF‑AGENC‑06 s’applique, imposant le taux normal de 20 %.  
> - Source : CGI Art. 256 et 278, référentiel Ateliers Michel (ligne 7).

### 4. Je remplace une fenêtre PVC Deceuninck 2 vantaux dans des bureaux (local professionnel). Quelle TVA ?

**Tableur dans le prompt** (❌ juste · ❌ source · 21.9 s)

> TVA 10 % (règle **TVA-RENO-STD-05**).

**Copilote + graphe** (✅ juste · ✅ source · 59.3 s · outils : catalogue, regle_tva)

> **TVA : 20 %**  
> 
> - Le produit « PVC‑FEN‑CONF‑04 » est une fenêtre PVC.  
> - Contexte : local professionnel → règle TVA‑NEUF‑AGENC‑06 s’applique.  
> - Source : CGI Art. 256 et 278, référentiel Ateliers Michel.

### 5. Quels fournisseurs ont un accord en vigueur aujourd'hui, et avec quelle remise ?

**Tableur dans le prompt** (✅ juste · ✅ source · 18.7 s)

> **Fournisseurs avec accord actif le 15 / 12 / 2026**
> 
> | Fournisseur | Remise négociée |
> |-------------|-----------------|
> | K‑Line | 8 % |
> | Deceuninck | 5 % |
> | Bubendorff | 6 % |
> | Somfy / Bubendorff | 6 % |
> 
> *Référence : Accords_Fournisseurs – accords valides jusqu’au 31 / 12 / 2026.*

**Copilote + graphe** (✅ juste · ✅ source · 38.6 s · outils : accords_fournisseurs)

> **Fournisseurs avec accord en vigueur aujourd’hui :**
> 
> | Fournisseur | Remise en vigueur |
> |-------------|-------------------|
> | Bubendorff | 6 % |
> | Deceuninck | 5 % |
> | K‑Line | 8 % |
> | Somfy / Bubendorff | 6 % |
> 
> **Justification :**
> 
> - Les accords listés comme « en_vigueur = true » proviennent de la source « 2‑Referentiels‑Ateliers‑Michel.xlsx › Accords_Fournisseurs ».
> - La remise correspond à la colonne « remise_pct » de chaque ligne.

### 6. Est-ce que j'ai encore une remise chez Millet sur la fenêtre bois mélèze ?

**Tableur dans le prompt** (✅ juste · ✅ source · 18.6 s)

> Non, l’accord avec Millet Portes & Fenêtres a expiré le 30 juin 2026 ; aucune remise n’est applicable aujourd’hui (2026‑12‑15).  
> **Code de règle** : *Accords_Fournisseurs – statut “Non”*

**Copilote + graphe** (✅ juste · ✅ source · 61.5 s · outils : catalogue, fiche_produit)

> Non, il n’y a plus de remise en vigueur chez Millet pour la fenêtre bois Mélèze ouvrant 68 mm double vitrage gaz argon.  
> 
> - La fiche produit indique un accord expiré (date fin 2026‑06‑30, en vigueur false).  
> - Aucun autre accord actif n’est référencé pour ce produit.

### 7. Chantier au 3e étage sans ascenseur : de combien je majore le temps de pose ?

**Tableur dans le prompt** (✅ juste · ✅ source · 4.6 s)

> **Majoration appliquée :** 15 % du temps de pose (code : **MAJ‑CHNT‑ACCES‑08**).

**Copilote + graphe** (✅ juste · ✅ source · 33.5 s · outils : majorations)

> **Majoration du temps de pose : +15 %**  
> 
> - Code de règle : MAJ‑CHNT‑ACCES‑08  
> - Source réglementaire : Conditions Générales FFB / CAPEB  
> - Mention obligatoire : Supplément logistique et manutention étage élevé sans ascenseur (+15 % temps MO)

### 8. Dépose totale de l'ancien dormant, en hyper-centre classé ABF : quelles majorations j'applique ?

**Tableur dans le prompt** (✅ juste · ✅ source · 19.8 s)

> Pour cette intervention, vous devez appliquer les deux majorations suivantes :
> 
> - **MAJ‑CHNT‑DEPOSE‑07** : dépose totale de l’ancien dormant → + 25 % du temps de main‑d’œuvre.  
> - **MAJ‑CHNT‑CENTRE‑09** : chantier en hyper‑centre ABF → + 10 % du temps de main‑d’œuvre.  
> 
> Ces deux majorations s’ajoutent aux temps de pose indiqués dans la grille tarifaire.

**Copilote + graphe** (✅ juste · ✅ source · 34.8 s · outils : majorations)

> **Majorations à appliquer :**
> 
> | Code | Majoration | % de majoration |
> |------|------------|-----------------|
> | MAJ‑CHNT‑CENTRE‑09 | Hyper‑centre piéton ou zone protégée ABF | 10 % |
> | MAJ‑CHNT‑DEPOSE‑07 | Dépose intégrale de l’ancien dormant scellé dans la maçonnerie | 25 % |
> 
> **Justification :**
> 
> - Le graphe de majorations indique que les contraintes « depose_totale » et « hyper_centre_abf » déclenchent respectivement les règles MAJ‑CHNT‑DEPOSE‑07 et MAJ‑CHNT‑CENTRE‑09.  
> - Les sources réglementaires sont la Charte ABF (voir MAJ‑CHNT‑CENTRE‑09) et le DTU 36.5 (voir MAJ‑CHNT‑DEPOSE‑07).

### 9. La porte d'entrée alu K-Line Graphik est-elle éligible RGE ? Quel est son Ud ?

**Tableur dans le prompt** (❌ juste · ✅ source · 5.8 s)

> La porte d’entrée alu K‑Line Graphik (réf. KL‑PORTE‑ALU‑03) est **éligible RGE** selon la règle **RGE‑PORTE‑03** (porte d’entrée isolante Ud ≤ 1,40 W/m²K).  
> Le **Ud** exact n’est pas renseigné dans le tableau de tarifs fourni ; il faudrait le vérifier auprès du fabricant ou du fournisseur pour confirmer la valeur précise.

**Copilote + graphe** (✅ juste · ✅ source · 45.9 s · outils : catalogue, fiche_produit)

> Oui, la porte d’entrée alu K‑Line Graphik (réf KL‑PORTE‑ALU‑03) est éligible RGE.  
> - **Ud = 1,1 W/m²K** (voir fiche produit).  
> - **Code règle** : RGE‑PORTE‑03 – « Ud ≤ 1,40 W/m²K » (source : référentiel RGE).

### 10. Quelle TVA pour la fenêtre alu KL-AIR ?

**Tableur dans le prompt** (❌ juste · ✅ source · 4.6 s)

> TVA 5,5 % (RGE‑FEN‑01).

**Copilote + graphe** (❌ juste · ✅ source · 57.6 s · outils : catalogue, regle_tva)

> Je ne peux pas déterminer le taux de TVA sans connaître le contexte du chantier.  
> - **Contexte requis** : logement de plus de 2 ans, logement de moins de 2 ans, ou local professionnel.  
> - **Action** : merci de préciser le type de chantier pour que je puisse appliquer la règle correspondante.


