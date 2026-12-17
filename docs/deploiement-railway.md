# Déployer en ligne : Neo4j sur AuraDB Free, backend et frontend sur Railway

L'application en ligne utilise trois briques :
- **Neo4j AuraDB Free** héberge le graphe. C'est gratuit, et le graphe du projet tient largement dans les limites.
- **Railway** fait tourner le backend (service `backend`) avec un volume pour la base SQLite et les fichiers déposés.
- **Railway** fait aussi tourner le frontend nginx (service `frontend`), qui relaie `/api` vers le backend par le
  réseau privé. C'est le seul service exposé sur Internet.

Railway n'a plus d'offre gratuite permanente : un compte neuf reçoit un crédit d'essai, puis il faut le plan Hobby,
autour de 5 $ par mois. Vérifiez les tarifs à jour sur https://railway.com/pricing.

## 1. Créer la base Neo4j sur AuraDB Free

1. Créez un compte sur https://console.neo4j.io, puis cliquez sur **New Instance** et choisissez **AuraDB Free**.
2. **Téléchargez le fichier d'identifiants** proposé à la création. Le mot de passe n'est affiché qu'une fois.
   Ce fichier contient :
   - `NEO4J_URI`, de la forme `neo4j+s://xxxxxxxx.databases.neo4j.io` ;
   - `NEO4J_USERNAME`, qui vaut en général `neo4j` ;
   - `NEO4J_PASSWORD`.
3. Attendez que l'instance soit au statut **Running**.

Gardez ce fichier hors du dépôt. Une instance Free inactive pendant quelques jours est mise en pause : relancez-la
depuis la console avant une démo.

Le graphe n'a pas besoin d'être chargé à la main : le backend le charge au premier démarrage (`CHARGER_GRAPHE=1`).

## 2. Créer le projet Railway

1. Créez un compte sur https://railway.com, en vous connectant avec GitHub.
2. Créez un projet avec **New Project**, puis **Deploy from GitHub repo**.
   - Railway doit avoir accès au dépôt `Mathis-TE/artisan-cowork`. Si vous n'en êtes pas propriétaire, son
     propriétaire autorise l'application GitHub de Railway.
   - Sans cet accès, utilisez la CLI Railway : `railway up` envoie le dossier local.
3. Créez deux services à partir du même dépôt et nommez-les exactement `backend` et `frontend`. Le frontend
   retrouve le backend grâce à ce nom.

## 3. Service `backend`

**Settings**
- **Branch** : la branche à déployer (par exemple `feature/parcours-devis-assiste`, puis `main` après fusion).
- **Root Directory** : laisser vide, car l'image se construit depuis la racine du dépôt.
- **Volume** : ajoutez un volume monté sur `/app/data`. Sans lui, la base et les envois sont perdus à chaque
  redéploiement.
- **Networking** : ne générez pas de domaine public. Le backend n'est joint que par le frontend.

**Variables**

| Variable | Valeur |
| :--- | :--- |
| `RAILWAY_DOCKERFILE_PATH` | `backend/Dockerfile` |
| `PORT` | `8000` |
| `HOST` | `::` (le réseau privé de Railway passe par IPv6) |
| `DATABASE_URL` | `sqlite:////app/data/app.db` |
| `CHARGER_GRAPHE` | `1` |
| `NEO4J_URI` | la valeur du fichier AuraDB (`neo4j+s://…`) |
| `NEO4J_USER` | `neo4j` |
| `NEO4J_PASSWORD` | la valeur du fichier AuraDB |
| `LLM_FOURNISSEUR` | `groq` |
| `GROQ_API_KEY` | votre clé Groq |
| `MISTRAL_API_KEY` | facultatif (OCR Mistral, sinon repli sur Groq) |
| `AUTH_UTILISATEUR` | `bruno` (l'identifiant de connexion) |
| `AUTH_MOT_DE_PASSE` | un mot de passe solide, **obligatoire en ligne** |
| `AUTH_SECRET` | une clé aléatoire longue, qui signe le cookie de session (voir ci-dessous) |

Pour générer `AUTH_SECRET` : `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. Sans
`AUTH_MOT_DE_PASSE`, l'application s'ouvre sans connexion ; avec un mot de passe mais sans `AUTH_SECRET`, le backend
refuse de démarrer. Changer `AUTH_SECRET` déconnecte tout le monde.

## 4. Service `frontend`

**Settings**
- **Branch** : la même que le backend.
- **Root Directory** : `frontend`.
- **Networking** : cliquez sur **Generate Domain**. C'est l'adresse publique de l'application.

**Variables**

| Variable | Valeur |
| :--- | :--- |
| `BACKEND_URL` | `http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:8000` |
| `RESOLVER` | `[fd12::10]` (le DNS interne de Railway) |

Railway fournit lui-même `PORT` au frontend : nginx écoute dessus.

## 5. Vérifier

- `https://<domaine-du-frontend>/api/health` doit répondre `{"status":"ok"}`.
- `https://<domaine-du-frontend>/api/produits` doit répondre 401 `{"detail":"Connexion requise."}` : l'API est
  protégée. L'application affiche la page de connexion ; après connexion, « Se déconnecter » est en haut à droite.
- Le premier démarrage du backend importe les données de Bruno et charge le graphe dans AuraDB. Le journal du
  service backend affiche alors le chargement du graphe, puis `Application startup complete`.
- Ouvrez l'application, puis **Question au référentiel** : une réponse sourcée confirme que le graphe AuraDB et Groq
  sont joignables.

## Points d'attention

- **Connexion** : un seul compte (Bruno). La session dure 12 h dans un cookie HttpOnly et Secure. Après 5 mots de
  passe faux en 15 minutes, une adresse IP est bloquée jusqu'à la fin des 15 minutes.
- **Erreur 502 sur `/api`** : le frontend ne joint pas le backend. Vérifiez que le service s'appelle bien `backend`,
  que `HOST` vaut `::` et que `PORT` vaut `8000`.
- **En local, rien ne change** : `docker compose up -d --build` utilise les valeurs par défaut (backend sur
  `backend:8000`, DNS de Docker, Neo4j local chargé par `graph-init`).
