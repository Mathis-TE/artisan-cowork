"""Erreurs des fournisseurs de LLM (Gemini, Groq, Ollama) -> réponses HTTP lisibles par le front (devis vocal)."""
from contextlib import contextmanager

from fastapi import HTTPException
from langchain_core.language_models import BaseChatModel


@contextmanager
def erreurs_llm(chat: BaseChatModel | None = None):
    """Traduit les erreurs de Groq et d'Ollama en réponses HTTP lisibles par le front."""
    import groq
    import httpx
    import ollama
    from google.genai import errors as gemini

    try:
        yield
    except gemini.APIError as e:
        if e.code == 429:
            if "spending cap" in (e.message or ""):
                raise HTTPException(429, "Gemini : plafond de dépenses mensuel du projet Google atteint. "
                                         "Relevez-le sur https://aistudio.google.com/spend.") from e
            raise HTTPException(429, "Quota de Gemini atteint : réessayez dans une minute.") from e
        raise HTTPException(502, f"Gemini a renvoyé une erreur : {e.message or e.status}") from e
    except groq.RateLimitError as e:
        raise HTTPException(429, "Quota du LLM atteint (offre gratuite Groq) : réessayez dans une minute.") from e
    except groq.APIError as e:
        raise HTTPException(502, f"Le LLM a renvoyé une erreur : {e.message}") from e
    except httpx.ConnectError as e:
        raise HTTPException(503, "Modèle local injoignable : lancez Ollama (voir OLLAMA_URL).") from e
    except ollama.ResponseError as e:
        if e.status_code == 404:
            modele = getattr(chat, "model", "")
            raise HTTPException(503, f"Modèle local absent : lancez « ollama pull {modele} ».") from e
        raise HTTPException(502, f"Le LLM a renvoyé une erreur : {e.error}") from e
