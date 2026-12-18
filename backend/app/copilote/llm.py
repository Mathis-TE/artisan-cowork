"""Modèle de chat LangChain (Ollama en local, Hugging Face, Groq ou Gemini) et schéma du graphe lu par LangChain (Neo4jGraph).

- LLM_FOURNISSEUR         ollama (par défaut, modèle local pour le développement), huggingface, groq ou gemini
- LLM_MODEL               qwen3:8b pour Ollama, Qwen/Qwen4-35B-A3B pour Hugging Face, openai/gpt-oss-120b pour Groq,
                          GEMINI_MODEL ou gemini-2.5-flash pour Gemini (doit savoir appeler des outils)
- GEMINI_API_KEY          clé d'API Gemini (Google AI Studio), jamais dans le dépôt
- LLM_MAX_TOKENS          800 par défaut : plafond de chaque réponse
- OLLAMA_URL              http://localhost:11434 (http://host.docker.internal:11434 depuis Docker)
- LLM_NUM_CTX             8192 par défaut : fenêtre de contexte d'Ollama (sa valeur par défaut est trop courte
                          pour le prompt, les outils et leurs résultats)
- HF_TOKEN                jeton d'API Hugging Face (ou HUGGINGFACEHUB_API_TOKEN), jamais dans le dépôt
- HF_BASE_URL             https://router.huggingface.co/v1 par défaut (routeur Inference Providers compatible OpenAI)
"""
import logging
import os
from functools import lru_cache

from langchain_core.language_models import BaseChatModel

MODELES_PAR_DEFAUT = {
    "ollama": "qwen3:8b",
    "huggingface": "Qwen/Qwen4-35B-A3B",
    "groq": "openai/gpt-oss-120b",
    "gemini": "gemini-2.5-flash",
}
HF_BASE_URL_PAR_DEFAUT = "https://router.huggingface.co/v1"
log = logging.getLogger(__name__)


class LLMNonConfigure(RuntimeError):
    """Le fournisseur choisi n'a pas sa clé, ou son nom est inconnu : le message dit quoi définir."""
    pass


def fournisseur(nom: str | None = None) -> str:
    """Nom du fournisseur de LLM à utiliser (argument, sinon LLM_FOURNISSEUR, sinon ollama), vérifié."""
    nom = (nom or os.getenv("LLM_FOURNISSEUR", "ollama")).strip().lower() or "ollama"
    if nom not in MODELES_PAR_DEFAUT:
        raise LLMNonConfigure(f"LLM_FOURNISSEUR inconnu : {nom!r} (attendu : ollama, huggingface, groq ou gemini).")
    return nom


def creer_chat(modele: str | None = None, max_tokens: int | None = None, nom_fournisseur: str | None = None) -> BaseChatModel:
    """Modèle de chat du fournisseur configuré. modele / max_tokens / nom_fournisseur remplacent LLM_MODEL /
    LLM_MAX_TOKENS / LLM_FOURNISSEUR (le devis vocal a ses propres réglages, voir app/vocal/extraction.py)."""
    nom = fournisseur(nom_fournisseur)
    if nom == "gemini":  # LLM_MODEL vise le fournisseur du copilote : Gemini a son propre GEMINI_MODEL
        modele = modele or os.getenv("GEMINI_MODEL") or MODELES_PAR_DEFAUT[nom]
    elif nom_fournisseur is None:
        modele = modele or os.getenv("LLM_MODEL") or MODELES_PAR_DEFAUT[nom]
    else:
        modele = modele or MODELES_PAR_DEFAUT[nom]
    max_tokens = max_tokens or int(os.getenv("LLM_MAX_TOKENS", "800"))
    if nom == "ollama":
        from langchain_ollama import ChatOllama

        # reasoning=False : pas de phase de réflexion (qwen3), trop lente sur un portable
        return ChatOllama(model=modele, base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"), temperature=0,
                          num_predict=max_tokens, num_ctx=int(os.getenv("LLM_NUM_CTX", "8192")), reasoning=False,
                          client_kwargs={"timeout": 300})

    if nom == "gemini":
        cle = os.getenv("GEMINI_API_KEY")
        if not cle:
            raise LLMNonConfigure("Gemini non configuré : définissez GEMINI_API_KEY (voir .env.example).")
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=modele, google_api_key=cle, temperature=0, max_output_tokens=max_tokens,
                                      max_retries=1, timeout=120)

    if nom == "huggingface":
        cle = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
        if not cle:
            raise LLMNonConfigure("Copilote non configuré : définissez HF_TOKEN (voir .env.example).")
        from langchain_openai import ChatOpenAI

        base_url = os.getenv("HF_BASE_URL") or HF_BASE_URL_PAR_DEFAUT
        return ChatOpenAI(model=modele, api_key=cle, base_url=base_url, temperature=0, max_tokens=max_tokens,
                          max_retries=1, timeout=60)

    cle = os.getenv("GROQ_API_KEY")
    if not cle:
        raise LLMNonConfigure("Copilote non configuré : définissez GROQ_API_KEY (voir .env.example).")
    from langchain_groq import ChatGroq

    options = {}
    if effort := os.getenv("LLM_REASONING_EFFORT", "low"):
        options["reasoning_effort"] = effort
    return ChatGroq(model=modele, api_key=cle, temperature=0, max_tokens=max_tokens, max_retries=1, timeout=60,
                    **options)


def nom_modele(chat: BaseChatModel) -> str:
    """ChatOpenAI expose model_name, ChatOllama model."""
    return str(getattr(chat, "model_name", None) or getattr(chat, "model", None) or chat._llm_type)


@lru_cache
def schema_graphe() -> str | None:
    """Schéma Neo4j (labels, propriétés, relations) lu par LangChain, pour l'outil de requête Cypher libre.
    None si indisponible (APOC absent, Neo4j injoignable) : l'outil est alors simplement retiré."""
    try:
        from langchain_neo4j import Neo4jGraph

        mot_de_passe = os.getenv("NEO4J_PASSWORD")
        graphe = Neo4jGraph(url=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                            username=os.getenv("NEO4J_USER", "neo4j"), password=mot_de_passe or "sans-auth",
                            refresh_schema=True)
        schema = graphe.schema
        graphe.close()
        return schema
    except Exception as e:  # le copilote reste utilisable sans cet outil de secours
        log.warning("Schéma du graphe indisponible, outil requete_cypher désactivé : %s", e)
        return None
