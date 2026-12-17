"""Erreurs des fournisseurs de LLM (Gemini, Groq, Hugging Face, Ollama) -> réponses HTTP lisibles par le front (devis vocal)."""
from contextlib import contextmanager

from fastapi import HTTPException
from langchain_core.language_models import BaseChatModel


@contextmanager
def erreurs_llm(chat: BaseChatModel | None = None):
    """Traduit les erreurs de Groq, Gemini, Hugging Face (OpenAI) et d'Ollama en réponses HTTP lisibles par le front."""
    import httpx

    class _Absent(Exception):
        pass

    try:
        import groq
        GroqRateLimit, GroqAPIError = groq.RateLimitError, groq.APIError
    except ImportError:
        GroqRateLimit = GroqAPIError = _Absent

    try:
        import ollama
        OllamaResponseError = ollama.ResponseError
    except ImportError:
        OllamaResponseError = _Absent

    try:
        import openai
        OpenAIRateLimit, OpenAIAPIError = openai.RateLimitError, openai.APIError
    except ImportError:
        OpenAIRateLimit = OpenAIAPIError = _Absent

    try:
        from google.genai import errors as gemini
        GeminiAPIError = gemini.APIError
    except ImportError:
        GeminiAPIError = _Absent

    try:
        yield
    except GeminiAPIError as e:
        if getattr(e, "code", None) == 429:
            if "spending cap" in (getattr(e, "message", None) or ""):
                raise HTTPException(429, "Gemini : plafond de dépenses mensuel du projet Google atteint. "
                                         "Relevez-le sur https://aistudio.google.com/spend.") from e
            raise HTTPException(429, "Quota de Gemini atteint : réessayez dans une minute.") from e
        raise HTTPException(502, f"Gemini a renvoyé une erreur : {getattr(e, 'message', None) or getattr(e, 'status', e)}") from e
    except GroqRateLimit as e:
        raise HTTPException(429, "Quota du LLM atteint (offre gratuite Groq) : réessayez dans une minute.") from e
    except GroqAPIError as e:
        raise HTTPException(502, f"Le LLM a renvoyé une erreur : {getattr(e, 'message', e)}") from e
    except OpenAIRateLimit as e:
        raise HTTPException(429, "Quota du LLM atteint (Hugging Face) : réessayez dans une minute.") from e
    except OpenAIAPIError as e:
        raise HTTPException(502, f"Le LLM a renvoyé une erreur : {getattr(e, 'message', e)}") from e
    except httpx.ConnectError as e:
        raise HTTPException(503, "Modèle local injoignable : lancez Ollama (voir OLLAMA_URL).") from e
    except OllamaResponseError as e:
        if getattr(e, "status_code", None) == 404:
            modele = getattr(chat, "model", "")
            raise HTTPException(503, f"Modèle local absent : lancez « ollama pull {modele} ».") from e
        raise HTTPException(502, f"Le LLM a renvoyé une erreur : {getattr(e, 'error', e)}") from e
