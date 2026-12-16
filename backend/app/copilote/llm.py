"""Modèle de chat LangChain (Ollama en local ou Hugging Face) et schéma du graphe lu par LangChain (Neo4jGraph).

- LLM_FOURNISSEUR         ollama (par défaut, modèle local pour le développement) ou huggingface
- LLM_MODEL               qwen3:8b pour Ollama, Qwen/Qwen4-35B-A3B pour Hugging Face (doit savoir appeler des outils)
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

MODELES_PAR_DEFAUT = {"ollama": "qwen3:8b", "huggingface": "Qwen/Qwen4-35B-A3B"}
HF_BASE_URL_PAR_DEFAUT = "https://router.huggingface.co/v1"
log = logging.getLogger(__name__)


class LLMNonConfigure(RuntimeError):
    pass


def fournisseur() -> str:
    nom = os.getenv("LLM_FOURNISSEUR", "ollama").strip().lower() or "ollama"
    if nom not in MODELES_PAR_DEFAUT:
        raise LLMNonConfigure(f"LLM_FOURNISSEUR inconnu : {nom!r} (attendu : ollama ou huggingface).")
    return nom


def creer_chat() -> BaseChatModel:
    nom = fournisseur()
    modele = os.getenv("LLM_MODEL") or MODELES_PAR_DEFAUT[nom]
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", "800"))
    if nom == "ollama":
        from langchain_ollama import ChatOllama

        # reasoning=False : pas de phase de réflexion (qwen3), trop lente sur un portable
        return ChatOllama(model=modele, base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"), temperature=0,
                          num_predict=max_tokens, num_ctx=int(os.getenv("LLM_NUM_CTX", "8192")), reasoning=False,
                          client_kwargs={"timeout": 300})

    cle = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if not cle:
        raise LLMNonConfigure("Copilote non configuré : définissez HF_TOKEN (voir .env.example).")
    from langchain_openai import ChatOpenAI

    base_url = os.getenv("HF_BASE_URL") or HF_BASE_URL_PAR_DEFAUT
    return ChatOpenAI(model=modele, api_key=cle, base_url=base_url, temperature=0, max_tokens=max_tokens,
                      max_retries=1, timeout=60)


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
