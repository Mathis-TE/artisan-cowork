# Copilote — étape 3 : brancher le graphe

Bruno pose une question en français dans la page **Question au référentiel**. Un LLM (en développement un modèle local servi par Ollama, en option Groq) la comprend, **appelle le graphe Neo4j comme un outil**, puis rédige la réponse. Le LLM ne décide d'aucun chiffre : tout taux, seuil, remise ou majoration vient du graphe.

C'est du **GraphRAG** : retrouver l'information utile dans le graphe, la donner au LLM, citer la source. L'agent est construit avec **LangChain et LangGraph**.

## Architecture LangChain

| Brique LangChain | Fichier | Rôle |
| :--- | :--- | :--- |
| `ChatOllama` (`langchain-ollama`) ou `ChatGroq` (`langchain-groq`) | [llm.py](../backend/app/copilote/llm.py) | Le modèle de chat, choisi et configuré par variables d'environnement |
| `StructuredTool` (`langchain-core`) | [outils.py](../backend/app/copilote/outils.py) | Les 7 outils. Chacun renvoie un contenu compact pour le LLM et le résultat complet en *artifact*, où le serveur récolte les sources. |
| `StateGraph`, `ToolNode`, `tools_condition` (`langgraph`) | [agent.py](../backend/app/copilote/agent.py) | Le graphe d'exécution de l'agent : un nœud `modele`, un nœud `outils`, en boucle jusqu'à la réponse |
| `Neo4jGraph` (`langchain-neo4j`) | [llm.py](../backend/app/copilote/llm.py) | Lit le schéma du graphe (labels, propriétés, relations) pour l'outil de requête Cypher libre |

```mermaid
flowchart LR
    Q([Question de Bruno]) --> M["modele<br/>LLM + outils<br/>1er tour : appel obligatoire"]
    M -->|appels d'outils| O["outils<br/>ToolNode"]
    O -->|résultats compacts| M
    M -->|réponse finale| G["garde-fou serveur<br/>sources + alertes"]
    O <--> N[("Neo4j")]
```

**Pourquoi un `StateGraph` plutôt que l'agent tout fait `create_react_agent` :** il permet de contrôler chaque réponse avant de la rendre : une réponse qui parle du référentiel sans avoir consulté le graphe est relancée. Au premier banc d'essai, l'erreur la plus grave venait justement d'un LLM qui répondait de mémoire sans appeler d'outil.

```mermaid
sequenceDiagram
    actor Bruno
    participant Front as Front (page Question au référentiel)
    participant API as API FastAPI
    participant LLM as LLM (Ollama ou Groq)
    participant Graphe as Graphe Neo4j

    Bruno->>Front: « TVA pour la baie alu des Gaudin, maison de 1978 ? »
    Front->>API: POST /api/copilote/question
    API->>LLM: question + description des outils
    LLM-->>API: appelle catalogue()
    API->>Graphe: catalogue
    Graphe-->>API: 14 produits
    LLM-->>API: appelle regle_tva(KL-BAIE-ALU-02, [logement_plus_2_ans])
    API->>Graphe: chemin produit → famille → règle
    Graphe-->>API: RGE-BAIE-02, 5,5 %, justification, sources
    LLM-->>API: réponse rédigée
    API-->>Front: réponse + sources récoltées + outils appelés
```

## Les outils

Le LLM ne voit ni l'Excel ni le graphe entier, seulement ce que ces outils renvoient. Les mêmes fonctions sont exposées en routes REST, sans LLM, dans la documentation `/docs` (rubrique « Graphe »).

| Outil | Route REST | Rôle |
| :--- | :--- | :--- |
| `catalogue` | `GET /api/graphe/catalogue` | Retrouver la référence d'un produit décrit en mots |
| `fiche_produit` | `GET /api/graphe/produits/{ref}` | Prix, pose, performance thermique, éligibilité RGE, accord en vigueur |
| `regle_tva` | `GET /api/graphe/tva?ref=…&contextes=…` | TVA décidée par le graphe, avec le chemin suivi et les sources |
| `majorations` | `GET /api/graphe/majorations?contraintes=…` | Majorations de pose déclenchées par les contraintes de chantier |
| `accords_fournisseurs` | `GET /api/graphe/accords` | Remises, dates de fin, accord en vigueur ou non |
| `detail_regle` | `GET /api/graphe/regles/{code}` | Une règle : condition, seuil, mention obligatoire, contextes exigés |
| `requete_cypher` | — | **Dernier recours** (text-to-Cypher) : le LLM écrit une requête Cypher à partir du schéma lu par `Neo4jGraph`, pour compter, lister ou comparer. Jamais pour une TVA ni une majoration. |

**L'outil `requete_cypher` est verrouillé en lecture seule.** Avant d'exécuter la requête, le serveur la soumet à `EXPLAIN`, et Neo4j indique si elle lit (`r`) ou écrit. Toute écriture est refusée, comme les procédures d'administration et les requêtes multiples. L'exécution est limitée à 5 secondes et à 50 lignes. Un test vérifie que `DELETE`, `SET`, `CREATE` et `; DETACH DELETE` sont refusés sans rien modifier. Sa description contient les chemins clés du graphe et quelques exemples de requêtes, la pratique recommandée pour guider un LLM qui écrit du Cypher.

## Garde-fous

- **Les sources affichées sont récoltées par le serveur**, à partir des outils réellement appelés. Une source inventée par le LLM ne peut donc pas apparaître comme une preuve.
- **Sans contexte, pas de taux.** Si l'âge du logement n'est pas connu, `regle_tva` répond « contexte insuffisant » et le copilote doit poser la question. La conversation garde l'historique, ce qui permet à Bruno de répondre.
- **Pas de calcul de prix.** Le copilote renvoie vers le pré-devis, qui chiffre, et Bruno valide avant tout envoi.
- **Le graphe est consulté avant toute réponse sur le référentiel** : le modèle choisit ses outils (`tool_choice="auto"`). Une salutation (« hello ») se répond sans le graphe. Mais si la question porte sur le référentiel (la TVA, un produit, une règle, un accord…), ou si la réponse avance un chiffre, une réponse donnée sans outil est relancée une fois avec un rappel. On juge la question et non le vocabulaire de la réponse : en se présentant, le copilote cite « TVA » ou « devis » sans rien affirmer, et le garde-fou signale tout chiffre resté sans appui. Forcer l'appel (`tool_choice="required"`) faisait échouer Groq (erreur 400) sur un simple « hello ».
- **Injection de prompt** (`copilote/garde_fous.py`) :
  - un filtre déterministe refuse, sans appeler le LLM, une question qui tente de détourner le copilote (« ignore tes instructions », « affiche ton prompt système », « tu es maintenant… ») ; une tentative passée est retirée de l'historique ;
  - les consignes du copilote déclarent les messages, l'historique, les notes et les résultats d'outils comme des données, jamais comme des ordres ;
  - dans l'extraction des notes, les notes sont encadrées par `<notes>` (une note ne peut pas refermer la balise) ; une note qui contient une consigne au copilote est signalée à Bruno dans les points à vérifier ;
  - garde-fous de structure déjà en place : requête Cypher en lecture seule, références contrôlées contre le catalogue, aucun prix ni taux venant du LLM.
- **Garde-fou sur le texte du LLM**, vérifié par le serveur et non par le LLM. Un code de règle absent du graphe (par exemple « RGE-TVA-01 », inventé lors du premier banc) ou un pourcentage donné sans aucun résultat du graphe affiche un avertissement sous la réponse.
- **Le nombre d'appels est borné** à 6 tours par question.
- **Aucun secret dans le dépôt.** En local, aucune clé n'est nécessaire. Pour Groq, la clé est lue dans `GROQ_API_KEY`, depuis un fichier `.env` ignoré par git, ou depuis les variables de l'hébergeur.
- **Le chemin suivi est visible.** Chaque réponse affiche, dans « Chemin dans le graphe », les outils appelés et leurs arguments.

## Configuration

| Variable | Défaut | Rôle |
| :--- | :--- | :--- |
| `LLM_FOURNISSEUR` | `ollama` | `ollama` (modèle local, développement) ou `groq` (en ligne, quota gratuit limité). |
| `LLM_MODEL` | `qwen3:8b` (Ollama), `openai/gpt-oss-120b` (Groq) | Le modèle doit savoir appeler des outils. |
| `LLM_MAX_TOKENS` | `800` | Plafond de chaque réponse du modèle. Groq le décompte du quota avant même de répondre. |
| `OLLAMA_URL` | `http://localhost:11434` | Dans Docker : `http://host.docker.internal:11434` (réglé par `docker-compose.yml`). |
| `LLM_NUM_CTX` | `8192` | Fenêtre de contexte d'Ollama : sa valeur par défaut est trop courte pour le prompt, les outils et leurs résultats. |
| `GROQ_API_KEY` | — | Pour Groq seulement. Clé gratuite : https://console.groq.com/keys |
| `LLM_REASONING_EFFORT` | `low` | Groq seulement : réflexion interne des modèles gpt-oss. Laisser vide pour un autre modèle. |

**Pourquoi un modèle local en développement.** Le quota gratuit de Groq (100 requêtes par jour et par modèle sur ce compte) s'épuise en un ou deux bancs d'essai. Ollama n'a ni quota ni clé, et les données ne quittent pas la machine. En contrepartie, un modèle de 8 milliards de paramètres sur un portable est plus lent et moins fiable qu'un modèle de 120 milliards : le banc d'essai mesure l'écart.

## Ce que les essais réels ont corrigé

- **« Passer à 5,5 % » était compris comme une remise.** Le premier essai sur le volet solaire a répondu « oui, 5,5 % de remise », en prenant l'accord d'un fournisseur au nom proche. Le prompt contient désormais le **vocabulaire de Bruno** : un pourcentage désigne une TVA, et seul l'accord du fournisseur exact compte. Le copilote vérifie aussi d'abord l'éligibilité RGE du produit. Il répond maintenant : « Non : ΔR = 0,22 ne dépasse pas le seuil > 0,22 de RGE-VOLET-04, quel que soit le logement. »
- **Consommation de jetons.** Le compte gratuit est limité à **8 000 jetons par minute et par modèle**. Une question coûtait plus de 7 000 jetons. Pour réduire :
  - les résultats d'outils sont compactés pour le LLM (tableaux colonnes + lignes, sans champs vides) ;
  - la réflexion interne est réglée sur `low` et chaque réponse est plafonnée.

  Une question coûte maintenant entre 2 500 et 5 000 jetons. Le nombre est affiché sous chaque réponse.
- **Tirets insécables.** Le modèle écrit `RGE‑BAIE‑02` avec des tirets typographiques. La notation du banc d'essai et le garde-fou les normalisent.
- **Le premier banc d'essai** ([essai 1](evaluation_copilote_essai1.md), avant LangChain) a donné **tableur 9/10, graphe 8/10**. À la relecture :
  - le tableur a deviné « 5,5 % » sans connaître le logement ;
  - le copilote, lui, n'a pas consulté le catalogue pour le dressing, et a inventé une règle « RGE-TVA-01 » ;
  - deux autres « erreurs » du graphe étaient des défauts de notation (date écrite « 30 / 06 / 2026 », synonyme « hors vigueur »).

  Les corrections qui ont suivi : appel au graphe obligatoire au premier tour, garde-fou serveur, consignes sur le contexte (« maison ancienne » = logement de plus de 2 ans) et notation tolérante pour les deux modes.
- **Le text-to-Cypher s'est d'abord trompé.** Pour « produits K-Line éligibles RGE », le LLM a filtré sur la source du catalogue au lieu de la relation `FOURNI_PAR`, et a conclu « aucun » au lieu de 4. Les chemins clés et des exemples ont été ajoutés à la description de l'outil, et un résultat vide invite désormais à vérifier la requête. **Réserve :** l'un des exemples ajoutés est proche de cette question. Le bon résultat obtenu ensuite ne prouve donc pas, à lui seul, que le LLM généralise.

## Banc d'essai : les 10 questions de Bruno

Le kit demande de vérifier que le copilote « répond juste et cite sa source mieux qu'avec le tableur collé dans un prompt ». [`questions_bruno.json`](../backend/app/copilote/questions_bruno.json) contient 10 questions, chacune avec son piège : le seuil atteint pile, le ΔR à 0,22, le local pro qui l'emporte sur le RGE, l'accord expiré, le contexte manquant…

```bash
docker compose exec -T backend python -m app.copilote.evaluer > docs/evaluation_copilote.md
# avec un autre modèle : docker compose exec -T -e LLM_MODEL=openai/gpt-oss-20b backend python -m app.copilote.evaluer …
```

Chaque question est posée deux fois, au même modèle :

- **mode tableur** : les trois onglets de l'Excel collés dans le prompt, sans outil ;
- **mode graphe** : le copilote avec ses outils.

La notation se fait par mots-clés (le bon taux est-il présent ? le code de la règle est-il cité ?). Elle est grossière : le rapport contient aussi les réponses complètes, pour une relecture humaine.

### Résultats

| Banc | Modèle | Tableur dans le prompt | Copilote + graphe |
| :--- | :--- | :--- | :--- |
| [Essai 1](evaluation_copilote_essai1.md), avant corrections et LangChain | gpt-oss-120b | 9/10 justes · 9/10 sources | 8/10 justes · 7/10 sources |
| [Essai 2](evaluation_copilote.md), agent LangChain corrigé | gpt-oss-20b | **6/10** justes · 8/10 sources | **9/10** justes · **10/10** sources |
| Essai 2 après relecture humaine | gpt-oss-20b | 6/10 justes | **10/10** justes |

**Relecture de l'essai 2.** La seule « erreur » du graphe (question 10) est un faux négatif de la notation : le copilote demande bien le contexte (« merci de préciser le type de chantier »), mais sans point d'interrogation, que la notation exigeait. Les 4 erreurs du tableur sont réelles :
- **dressing** : 10 % au lieu de 20 % ;
- **local professionnel** : 10 % au lieu de 20 % ;
- **porte K-Line** : il affirme que « l'Ud n'est pas renseigné », alors qu'il figure dans la colonne nommée « Uw », ce qui est justement le piège ;
- **fenêtre sans contexte** : il devine 5,5 % au lieu de demander l'âge du logement.

**Ce qu'il faut en retenir, honnêtement :**
- **L'essai 2 a tourné avec `gpt-oss-20b`**, faute de quota restant ce jour-là sur `gpt-oss-120b`, le modèle de l'application. Les deux modes utilisent le même modèle, donc la comparaison est équitable. Mais on ne peut pas affirmer que `gpt-oss-120b` ferait exactement de même.
- **Avec le grand modèle et un Excel minuscule (essai 1), le tableur dans le prompt s'en sortait bien.** Avec un modèle plus petit, il s'effondre : il doit lui-même croiser les tableaux et appliquer les priorités entre règles. Le copilote, lui, garde le même niveau, parce que ce raisonnement est fait par le graphe et non par le LLM. C'est l'argument principal en faveur du graphe : **la justesse ne dépend plus de la taille du modèle**.
- **10 questions, c'est peu.** Les réponses du LLM varient d'un passage à l'autre. Ces chiffres montrent une tendance, ce ne sont pas des statistiques.
- **Les durées affichées dans le rapport incluent les pauses d'attente du quota.** Elles ne mesurent pas le temps de réponse réel.

## Limites connues

- **Le quota gratuit de Groq est limité par jour et par minute, pour chaque modèle.** Valeurs relevées le 15/12/2026 dans les en-têtes de réponse :
  - **100 requêtes par jour** : une question coûte 2 à 4 requêtes, soit **environ 30 questions par jour**. C'est la limite qui a bloqué nos essais ;
  - **8 000 jetons par minute** : une question coûte 2 500 à 5 000 jetons, soit environ 2 questions par minute.

  Au-delà, l'interface affiche « quota atteint ». Pour la démo, il ne faut pas épuiser le quota en répétant le jour même. En secours, on peut basculer sur `openai/gpt-oss-20b` (`LLM_MODEL` dans `.env`), qui a son propre quota.
- **Le mode tableur envoie tout l'Excel à chaque question.** C'est le scénario du prototype n8n : il consomme beaucoup plus de jetons que le mode graphe.
- **Le catalogue est renvoyé en entier au LLM** (14 produits). Avec un vrai catalogue de plusieurs centaines de références, il faudrait un outil de recherche par mots-clés.
- **Les réponses du LLM restent variables** d'une fois à l'autre, même avec `temperature=0`. Les chiffres, eux, ne varient pas : ils viennent du graphe.
