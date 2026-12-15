"""Agent du copilote, construit avec LangChain et LangGraph.

Le graphe d'exécution LangGraph alterne deux nœuds jusqu'à la réponse finale :
  modele  le LLM (ChatOllama en local, ChatGroq en ligne) lit la conversation et choisit les outils à appeler ;
  outils  un ToolNode exécute ces outils sur le graphe Neo4j et renvoie leurs résultats au LLM.
Au premier tour, le LLM est obligé d'appeler un outil (tool_choice="required") : il ne peut pas répondre
de mémoire sans avoir consulté le graphe. Ollama ignore tool_choice : si la première réponse n'appelle aucun
outil, l'agent la relance une fois avec un rappel (et le garde-fou signale tout chiffre resté sans appui). De même, une
réponse donnée juste après un appel d'outil en erreur est relancée une fois pour que le LLM corrige son appel.

Les sources affichées à Bruno sont récoltées par le serveur dans les résultats des outils (artifacts), pas dans
le texte du LLM, et un garde-fou déterministe signale ce que le texte affirme sans appui dans le graphe.
"""
import re
from dataclasses import dataclass, field
from datetime import date

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from .llm import nom_modele
from .outils import compacter  # noqa: F401  (réexporté : utilisé par les tests et le banc d'essai)

PROMPT_SYSTEME = """Tu es le copilote des Ateliers Michel, une menuiserie RGE près d'Angers. Tu réponds à Bruno, \
le codirigeant, qui chiffre les devis.

Règles, sans exception :
1. Tout chiffre (taux de TVA, seuil, remise, prix, majoration, date) vient d'un outil appelé dans cette \
conversation. Jamais de ta mémoire, jamais d'une estimation.
2. Pour une TVA, appelle toujours regle_tva avec les contextes que tu peux déduire de la question (liste vide \
sinon) : c'est le graphe qui dit si le contexte manque, et alors seulement tu poses la question à Bruno. Traduction \
du contexte : « maison ancienne », « maison de 1978 », « années 90 » = logement_plus_2_ans ; « neuf », \
« construction récente » = logement_moins_2_ans ; bureaux, commerce, cabinet = local_professionnel. Si on te demande \
si un produit peut passer à 5,5 % sans préciser le logement, vérifie son éligibilité RGE dans sa fiche produit : s'il \
n'est pas éligible, réponds non avec la raison.
3. Un produit décrit en mots (« dressing », « baie alu ») : cherche-le toujours dans le catalogue avant de \
demander quoi que ce soit à Bruno. Ne demande une référence que si plusieurs produits correspondent.
4. Cite le code de la règle et sa source réglementaire. Signale toute réserve « À vérifier » renvoyée par un outil.
5. Un accord fournisseur ne compte que s'il est en_vigueur.
6. Tu ne calcules pas le prix d'un devis : le module pré-devis le fait et Bruno le valide.
7. Si les outils ne permettent pas de répondre, dis-le. N'invente jamais un code de règle : cite uniquement ceux \
que les outils t'ont renvoyés.
8. Ne cite jamais le nom technique des outils : parle du référentiel ou du graphe.
9. La requête Cypher libre est un dernier recours, pour compter, lister ou comparer quand aucun autre outil ne \
convient. Jamais pour une TVA ni une majoration.

Vocabulaire de Bruno :
- « passer à 5,5 % », « à 10 % », « à 20 % » : il parle du taux de TVA, jamais d'une remise.
- « RGE », « éligible » : le critère thermique d'une règle RGE, qui donne droit à la TVA à 5,5 %.
- Une remise vient d'un accord fournisseur. Pour l'accord d'un produit précis, consulte sa fiche produit : seul l'accord de son fournisseur exact compte, jamais celui d'un fournisseur au nom proche.

Réponds en français, brièvement : la réponse d'abord, puis la justification en une à trois puces.
Date du jour : {aujourdhui}."""

MESSAGE_TROP_DE_TOURS = "Je n'ai pas pu conclure : la question demande trop d'étapes. Reformulez-la plus simplement."


@dataclass
class AppelOutil:
    nom: str
    arguments: dict
    resultat: dict | None = None
    erreur: str | None = None


@dataclass
class Reponse:
    reponse: str
    sources: list[str] = field(default_factory=list)
    outils: list[AppelOutil] = field(default_factory=list)
    modele: str = ""
    jetons: int = 0  # consommés sur tous les tours (l'offre gratuite de Groq en limite le nombre par minute)
    alertes: list[str] = field(default_factory=list)  # ce que le texte affirme sans appui dans le graphe


RAPPEL_OUTIL = ("Tu n'as consulté aucun outil. Appelle d'abord l'outil adapté pour lire le référentiel, "
                "puis réponds uniquement à partir de son résultat.")


RAPPEL_ERREUR = ("Ton dernier appel d'outil a échoué. Corrige-le (par exemple avec la référence exacte du catalogue "
                 "indiquée dans l'erreur) et rappelle l'outil avant de répondre. S'il manque une information que "
                 "seul Bruno connaît, pose-lui la question.")


RAPPEL_TVA = ("Tu donnes un taux de TVA sans l'avoir demandé au graphe. Appelle regle_tva avec la référence du "
              "produit et le contexte du logement, puis réponds uniquement à partir de son résultat.")


def _rappel(messages: list[BaseMessage], deja_consulte: bool, texte: str, question: str) -> str | None:
    """`messages` : ceux produits depuis la question ; `texte` : la réponse que le LLM s'apprête à donner ;
    `question` : ce que Bruno a écrit (question et historique)."""
    if not deja_consulte:
        return RAPPEL_OUTIL
    derniers = []
    for m in reversed(messages):  # résultats du dernier tour d'outils
        if not isinstance(m, ToolMessage):
            break
        derniers.append(m)
    # un seul appel en erreur suffit : un appel réussi dans le même tour ne doit pas le masquer
    if any(m.status == "error" for m in derniers):
        return RAPPEL_ERREUR
    tva_calculee = any(m.name == "regle_tva" and m.status != "error" for m in messages if isinstance(m, ToolMessage))
    if _donne_un_taux_de_tva(texte, question) and not tva_calculee:
        return RAPPEL_TVA
    return None


_TVA = re.compile(r"\bTVA\b", re.IGNORECASE)


def _donne_un_taux_de_tva(texte: str, question: str = "") -> bool:
    """Seul regle_tva tranche un taux de TVA : la fiche produit ne dit que l'éligibilité RGE.
    Un pourcentage repris de la question (« je peux le passer à 5,5 % ? » → « non ») n'est pas un taux donné."""
    return bool(_TVA.search(texte) and _pourcentages_nouveaux(texte, question))


def _pourcentages_nouveaux(texte: str, question: str) -> list[str]:
    """Pourcentages du texte, sauf ceux que Bruno a lui-même écrits : ils ne viennent pas du LLM."""
    deja_dits = {_en_nombre(p.rstrip("% ")) for p in _POURCENTAGE.findall(question)}
    return [p for p in _POURCENTAGE.findall(texte) if _en_nombre(p.rstrip("% ")) not in deja_dits]


def _texte_de_bruno(messages: list[BaseMessage]) -> str:
    return "\n".join(m.content for m in messages if isinstance(m, HumanMessage) and isinstance(m.content, str))


def _texte(message: AIMessage) -> str:
    return message.content if isinstance(message.content, str) else message.text


def _message_erreur(e: Exception) -> str:
    return str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)


def _depuis_la_question(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Messages produits depuis la dernière question de Bruno."""
    derniere = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    return messages[derniere + 1:]


def construire_agent(chat: BaseChatModel, outils: list[BaseTool], systeme: str):
    def modele(etat: MessagesState):
        deja_consulte = any(isinstance(m, ToolMessage) for m in _depuis_la_question(etat["messages"]))
        lie = chat.bind_tools(outils, tool_choice="auto" if deja_consulte else "required")
        entree = [SystemMessage(systeme), *etat["messages"]]
        reponse = lie.invoke(entree)
        if not reponse.tool_calls and (
                rappel := _rappel(_depuis_la_question(etat["messages"]), deja_consulte, _texte(reponse),
                                  _texte_de_bruno(etat["messages"]))):
            # Un petit modèle répond trop tôt : sans avoir consulté le graphe (Ollama ignore tool_choice), juste
            # après un appel en erreur dont il a pourtant trouvé la correction, ou avec un taux de TVA que
            # regle_tva n'a pas calculé. On le relance une fois avec un rappel explicite, qui n'entre pas dans
            # l'historique.
            reponse = lie.invoke([*entree, reponse, HumanMessage(rappel)])
        return {"messages": [reponse]}

    graphe = StateGraph(MessagesState)
    graphe.add_node("modele", modele)
    graphe.add_node("outils", ToolNode(outils, handle_tool_errors=_message_erreur))
    graphe.add_edge(START, "modele")
    graphe.add_conditional_edges("modele", tools_condition, {"tools": "outils", "__end__": "__end__"})
    graphe.add_edge("outils", "modele")
    return graphe.compile()


def repondre(question: str, chat: BaseChatModel, outils: list[BaseTool], executeur,
             historique: list[dict] | None = None, max_tours: int = 6, aujourdhui: date | None = None) -> Reponse:
    """`executeur` (classe Outils) sert au garde-fou : il donne les codes de règles connus du graphe."""
    systeme = PROMPT_SYSTEME.format(aujourdhui=(aujourdhui or date.today()).isoformat())
    messages: list[BaseMessage] = [
        HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"])
        for m in historique or [] if m.get("role") in ("user", "assistant") and m.get("content")]
    messages.append(HumanMessage(question))

    agent = construire_agent(chat, outils, systeme)
    etat = {"messages": messages}
    termine = True
    try:
        # chaque tour = un passage par « modele » puis par « outils »
        for etat in agent.stream({"messages": messages}, {"recursion_limit": 2 * max_tours}, stream_mode="values"):
            pass
    except GraphRecursionError:
        termine = False

    produits = _depuis_la_question(etat["messages"])
    appels: dict[str, AppelOutil] = {}
    jetons = 0
    for m in produits:
        if isinstance(m, AIMessage):
            jetons += (m.usage_metadata or {}).get("total_tokens", 0)
            for tc in m.tool_calls:
                appels[tc["id"]] = AppelOutil(tc["name"], tc["args"])
        elif isinstance(m, ToolMessage) and m.tool_call_id in appels:
            a = appels[m.tool_call_id]
            if m.status == "error":
                a.erreur = str(m.content)
            else:
                a.resultat = m.artifact
    liste = [a for a in appels.values() if a.resultat is not None or a.erreur is not None]

    dernier = produits[-1] if produits else None
    if termine and isinstance(dernier, AIMessage) and not dernier.tool_calls:
        texte = dernier.content if isinstance(dernier.content, str) else dernier.text
    else:
        texte = MESSAGE_TROP_DE_TOURS
    return Reponse(texte, _sources(liste), liste, nom_modele(chat), jetons,
                   verifier(texte, liste, executeur, _texte_de_bruno(messages)))


_TIRETS = re.compile("[\u2010\u2011\u2012\u2013\u2212]")
_CODE_REGLE = re.compile(r"\b(?:RGE|TVA|MAJ)(?:-[A-Z0-9]+)+\b")
_POURCENTAGE = re.compile(r"\d+(?:[.,]\d+)?\s*%")


def verifier(texte: str, appels: list[AppelOutil], executeur, question: str = "") -> list[str]:
    """Garde-fou déterministe sur le texte du LLM : il ne dépend pas de sa bonne volonté.
    `question` : ce que Bruno a écrit ; les pourcentages qu'il a lui-même donnés ne sont pas vérifiés."""
    alertes = []
    texte = _TIRETS.sub("-", texte)
    connus = executeur.codes_regles() if hasattr(executeur, "codes_regles") else None
    if connus is not None:
        inventes = sorted({c for c in _CODE_REGLE.findall(texte) if c not in connus})
        if inventes:
            alertes.append(f"Code de règle absent du référentiel : {', '.join(inventes)}. Ne pas s'y fier.")
    pourcentages = _pourcentages_nouveaux(texte, question)
    if not any(a.resultat for a in appels):
        if pourcentages:
            alertes.append("Chiffre donné sans consulter le graphe : à vérifier avant de l'utiliser.")
        return alertes
    # Un outil a répondu, mais chaque pourcentage du texte doit figurer dans un résultat réussi :
    # sinon le LLM a pu compléter de mémoire ce qu'un appel en erreur n'a pas fourni.
    connus_nombres = set()
    for a in appels:
        if a.resultat:
            _nombres(a.resultat, connus_nombres)
    absents = []
    for p in pourcentages:
        affiche = re.sub(r"\s*%", " %", p)
        if _en_nombre(p.rstrip("% ")) not in connus_nombres and affiche not in absents:
            absents.append(affiche)
    if absents:
        alertes.append(f"Chiffre absent des résultats du graphe : {', '.join(absents)}. "
                       "À vérifier avant de l'utiliser.")
    if _donne_un_taux_de_tva(texte, question) and not any(a.nom == "regle_tva" and a.resultat for a in appels):
        alertes.append("Taux de TVA donné sans le calcul du graphe : à vérifier avant de l'utiliser.")
    return alertes


# Dans un texte, seul un nombre suivi de « % » compte (« +15% temps MO ») : le 10 de AGENC-DRESSING-10
# ou d'un numéro de ligne n'appuie pas un « 10 % » inventé.
_NOMBRE_POURCENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def _en_nombre(texte: str) -> float:
    return float(texte.strip().replace(",", "."))


def _nombres(valeur, vus: set[float]) -> None:
    """Les valeurs numériques d'un résultat d'outil, et les pourcentages écrits dans ses textes."""
    if isinstance(valeur, bool):
        return
    if isinstance(valeur, (int, float)):
        vus.add(float(valeur))
    elif isinstance(valeur, str):
        vus.update(_en_nombre(n) for n in _NOMBRE_POURCENT.findall(valeur))
    elif isinstance(valeur, dict):
        for v in valeur.values():
            _nombres(v, vus)
    elif isinstance(valeur, list):
        for v in valeur:
            _nombres(v, vus)


def _sources(appels: list[AppelOutil]) -> list[str]:
    vues: dict[str, None] = {}
    for a in appels:
        for s in (a.resultat or {}).get("sources", []):
            if s:
                vues.setdefault(s, None)
    return list(vues)
