# Scénario de la vidéo de démonstration (10 minutes)

Fil rouge : **Bruno chiffre l'affaire Pasquier**, de la visite jusqu'au PDF, puis montre le reste de son quotidien
(factures fournisseurs, comptabilité, planning) et ce qui rend le copilote fiable (graphe, garde-fous).

## Avant de filmer

1. Dans `.env` : `LLM_FOURNISSEUR=groq` (la clé `GROQ_API_KEY` doit être renseignée).
2. Base de démonstration propre :
   ```bash
   docker compose down
   docker volume rm copilote-ateliers-michel_backend-data   # efface les devis et notes de test
   docker compose up -d --build
   ```
   Au redémarrage, l'application recharge le référentiel, les 4 affaires (Gaudin, Pasquier, SCI Tilleuls, Rouxel),
   la comptabilité 2026 et le planning des poses.
3. Ouvrir à l'avance :
   - l'onglet `http://localhost:3000/affaires` ;
   - l'onglet Neo4j Browser `http://localhost:7474`, avec « No authentication » (pas de mot de passe en local).
4. Garder sous la main :
   - `docs/demo/note-pasquier-photo.jpg`, la note manuscrite à « photographier » ;
   - `docs/demo/memo-pasquier-depose.m4a`, à jouer sur le haut-parleur si le micro refuse ;
   - `data/03-Factures-fournisseurs-scannees/scan_DOC_20260452.jpg`, la facture Menuiz'Ouest, avec « voir avoir » écrit à la main.
5. Autoriser le micro pour `localhost:3000` dans le navigateur.

Quota Groq : une prise complète consomme environ 12 requêtes (sur 100 par jour) et environ 15 000 jetons. La limite
est de 8 000 jetons par minute : **laisser environ 20 secondes entre deux générations de devis**. En cas de
dépassement, l'application retente une fois, puis bascule sur l'extraction simplifiée, signalée par un bandeau orange.

## Déroulé

### 0:00 – 1:00 · Le pipeline

- **Écran :** menu **Affaires**, page « Pipeline des affaires ».
- **À dire :** « Bruno, menuisier RGE, suit ses affaires comme dans un CRM : premier contact, visite, devis à faire,
  envoyé, signé. Les quatre chantiers de la semaine sont en phase Visite. »
- **Clic :** sur la carte **Pasquier — 4 fenêtres PVC, appartement**, changer le sélecteur **Phase** sur
  « Devis à faire ». La carte change de colonne.
- **Clic :** sur le nom **Pasquier** de la carte, qui ouvre la fiche client.

### 1:00 – 2:00 · La fiche Pasquier

- **Écran :** fiche client, avec le chantier (ville, 3e étage, sans ascenseur, budget annoncé 6 000 €) et les notes.
- **À dire :** « Tout ce que Bruno sait du chantier est ici. La note tapée après la visite a été reprise telle
  quelle : *4 fenêtres pvc 2v, dont 1 cintrée, 3e étage sans ascenseur*. Ce sont ses mots et ses abréviations,
  pas un formulaire. »
- **Montrer :** les boutons **Modifier la note** et **Supprimer la note**. Les notes restent sous la main de Bruno.

### 2:00 – 3:00 · Une note photo et une note vocale

- **Clic :** onglet **Photo**, puis **Prendre ou choisir une photo**, puis `note-pasquier-photo.jpg`.
  - Le texte lu apparaît dans le champ : « 1 fenêtre cintrée salon : prévoir modèle spécial, voir Kpro ».
  - **Clic :** **Ajouter la note**.
- **À dire :** « Sur le chantier, Bruno photographie son carnet. La lecture se fait par OCR, et il relit avant
  d'enregistrer. »
- **Clic :** onglet **Vocal**, puis **Enregistrer**, puis dire : « Chez Madame Pasquier, il faudra déposer
  entièrement les anciennes fenêtres en bois. », puis **Arrêter**.
  - La transcription apparaît. Corriger un mot si besoin, puis **Ajouter la note**.
- **À dire :** « En voiture, il dicte. Whisper transcrit en moins d'une seconde. »

### 3:00 – 6:00 · Générer, trancher, relire, discuter

1. **Clic :** **Générer un devis**. Les trois notes sont cochées. Clic sur **Générer le devis**.
   - **À dire :** « Le copilote lit les notes et propose des produits du catalogue, chacun avec la phrase qui le
     justifie. Il ne calcule rien. Les prix, la pose et la TVA sortent du moteur de chiffrage et du graphe. »
2. **Montrer :** le bloc **Questions à trancher** : « Le logement a-t-il plus de 2 ans ? » et « S'agit-il d'un
   local professionnel ? ».
   - **À dire :** « La TVA dépend de l'âge du logement. Les notes ne le disent pas, donc le copilote ne devine pas :
     la TVA est bloquée tant que Bruno n'a pas répondu. »
   - **Clic :** **Oui**, puis **Non**, puis **Recalculer**. La TVA passe à 5,5 % (règle RGE-FEN-01).
3. **Montrer :** le bloc **Chantier**.
   - 3e étage sans ascenseur : majoration MAJ-CHNT-ACCES-08 (+15 % de temps de pose).
   - Dépose intégrale, tirée de la note vocale : MAJ-CHNT-DEPOSE-07 (+25 %).
   - Chaque fait est suivi de sa citation.
4. **Montrer :** **Points à vérifier**, avec la fenêtre cintrée (modèle spécial à demander à Kpro). Ce point n'est
   pas bloquant.
5. **Discussion**, dans **Discuter avec le copilote** :
   - taper « Pourquoi la TVA est à 5,5 % sur ces fenêtres ? ». La réponse cite RGE-FEN-01 et Uw = 1,15, et
     signale que le facteur solaire Sw est à vérifier.
   - **À dire :** « Il explique avec les règles du graphe, et il dit aussi ce qu'il ne sait pas. »
   - taper « D'où vient la majoration de 15 % ? ». La réponse cite MAJ-CHNT-ACCES-08 et sa mention obligatoire.
6. **Montrer :** la carte **Sources** en bas : catalogue, règles, et numéro de chaque note utilisée.

### 6:00 – 7:00 · Valider et produire le PDF

- **Montrer :** le bouton **Valider et générer le PDF**, grisé.
- **À dire :** « Garde-fou : tant que chaque ligne n'est pas vérifiée, rien ne part. »
- **Clic :** cocher **Vérifié** sur chaque ligne. Le bouton s'active. Clic dessus.
- **Écran :** document client « DEVIS N° D2026-… », avec les mentions obligatoires, puis la fenêtre d'impression.
  Choisir « Enregistrer au format PDF ».
- **Retour** au pipeline : Pasquier est passé en « Devis envoyé ».

### 7:00 – 8:30 · Factures, comptabilité, planning

- **Menu Factures fournisseurs :** **Scanner une facture**, puis `scan_DOC_20260452.jpg`. Le copilote est nécessaire ici.
  - **À dire :** « Bruno photographie la facture Menuiz'Ouest. L'OCR lit les lignes, le code vérifie les totaux et
    compare chaque prix à l'accord négocié. »
  - **Montrer :** le statut « avoir attendu », tiré de la mention manuscrite « voir avoir », et le badge « Passée
    depuis le scan » : la facture est entrée au journal des achats. Le volet battant bois VB-BOIS reste non relié au
    catalogue, sans être inventé.
  - **Menu Alertes & brief :** les nouvelles alertes « FA5369 : avoir attendu de Menuiz'Ouest » et « 1 ligne hors
    catalogue » sont apparues. **À dire :** « Rien n'est saisi deux fois : le scan alimente la compta et les alertes. »
- **Menu Comptabilité :**
  - **Montrer :** le facturé 2026, l'encaissé, les achats (qui incluent maintenant la facture scannée) et le reste à
    encaisser ;
  - **Montrer :** la TVA et la marge réelle par client ;
  - **À dire :** « Le bouton d'import accepte le prochain export CSV, sans doublons. »
- **Menu Planning des poses :**
  - **Avant :** dans **Affaires**, passer Pasquier en « Signé ». Son devis passe en signé, et sa pose arrive dans
    « À planifier ».
  - **Clic :** **Planifier**, puis saisir la semaine « S52 », le jour « lundi » et l'équipe, puis **Enregistrer**.
    **À dire :** « Plus de tableur : le chantier signé arrive tout seul au planning, avec les heures du devis. »
  - **Montrer :** les heures prévues face aux heures réelles, l'écart par ouvrage et les retours SAV ;
  - **À dire :** « C'est ce qui permettra d'ajuster les temps de pose du référentiel. »

### 8:30 – 10:00 · Le catalogue, le graphe et les garde-fous

- **Menu Référentiel & partenaires :** **Ajouter un produit**, par exemple une fenêtre PVC Deceuninck avec un Uw de
  1,1, puis **Enregistrer**. Le message « base et graphe du copilote à jour » s'affiche.
  - **À dire :** « Bruno tient son catalogue lui-même. Le moteur de prix et le graphe du copilote changent en même
    temps : le nouveau produit est tout de suite éligible à la TVA à 5,5 %, sans script ni Excel. »

- **Neo4j Browser :**
  ```cypher
  MATCH p = (:Produit {ref: 'PVC-FEN-CONF-04'})-[*1..2]-() RETURN p LIMIT 40
  ```
  - **À dire :** « Voici ce que le copilote interroge : le produit, son fournisseur Deceuninck, sa catégorie, et la
    règle RGE-FEN-01 qui le rend éligible à 5,5 %. Le LLM ne lit pas un PDF : il suit ces liens, et chaque
    réponse cite le nœud d'où elle vient. »
- **Retour à l'application, menu Question au référentiel :** poser une question hors sujet (« Écris-moi un poème
  sur la mer »). Le copilote recentre sur le métier.
- **Conclusion :** « Trois garde-fous :
  1. le LLM extrait, le moteur calcule ;
  2. une TVA incertaine est bloquée, et une question est posée ;
  3. aucun devis ne part sans la validation de Bruno, ligne par ligne. »

## Si quelque chose casse pendant la prise

- **Bandeau orange « Extraction simplifiée »** : le quota par minute est atteint. Attendre 30 secondes, puis
  **Régénérer le devis**.
- **« Lecture impossible » sur la photo ou le vocal** : vérifier que `GROQ_API_KEY` est bien chargé. Après
  modification du `.env`, lancer `docker compose up -d --build backend`.
- **Mistral OCR** : il répond 402 tant que l'abonnement Mistral n'est pas activé. L'OCR bascule alors
  automatiquement sur Groq, sans effet visible.
