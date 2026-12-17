"""Le graphe exposé par l'API : les mêmes outils pour Bruno (routes /graphe) et pour le LLM (route /copilote)."""
from contextlib import contextmanager
from datetime import date
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from neo4j import Driver
from pydantic import BaseModel, Field

from langchain_core.language_models import BaseChatModel

from .copilote.agent import repondre
from .copilote.llm import LLMNonConfigure, creer_chat, schema_graphe
from .copilote.outils import Outils, outils_langchain

router = APIRouter()


def get_graphe(request: Request) -> Driver:
    return request.app.state.graphe


@lru_cache
def _chat() -> BaseChatModel:
    return creer_chat()


def get_chat() -> BaseChatModel:
    try:
        return _chat()
    except LLMNonConfigure as e:
        raise HTTPException(503, str(e)) from e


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


def get_schema() -> str | None:
    """Schéma du graphe lu par LangChain : active l'outil de requête Cypher libre."""
    return schema_graphe()


def _outil(driver: Driver, aujourdhui: date | None, nom: str, **arguments) -> dict:
    try:
        return Outils(driver, aujourdhui or date.today()).executer(nom, arguments)
    except KeyError as e:
        raise HTTPException(404, e.args[0]) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# ---------- Graphe : réponses déterministes et sourcées ----------
@router.get("/graphe/catalogue", tags=["Graphe"])
def graphe_catalogue(driver: Driver = Depends(get_graphe)):
    return _outil(driver, None, "catalogue")


@router.get("/graphe/produits/{ref}", tags=["Graphe"])
def graphe_produit(ref: str, aujourdhui: date | None = None, driver: Driver = Depends(get_graphe)):
    return _outil(driver, aujourdhui, "fiche_produit", ref=ref)


@router.get("/graphe/tva", tags=["Graphe"])
def graphe_tva(ref: str, contextes: list[str] = Query(default=[]), driver: Driver = Depends(get_graphe)):
    """Ex. /api/graphe/tva?ref=KL-BAIE-ALU-02&contextes=logement_plus_2_ans"""
    return _outil(driver, None, "regle_tva", ref=ref, contextes=contextes)


@router.get("/graphe/majorations", tags=["Graphe"])
def graphe_majorations(contraintes: list[str] = Query(default=[]), driver: Driver = Depends(get_graphe)):
    return _outil(driver, None, "majorations", contraintes=contraintes)


@router.get("/graphe/accords", tags=["Graphe"])
def graphe_accords(aujourdhui: date | None = None, driver: Driver = Depends(get_graphe)):
    return _outil(driver, aujourdhui, "accords_fournisseurs")


@router.get("/graphe/regles/{code}", tags=["Graphe"])
def graphe_regle(code: str, driver: Driver = Depends(get_graphe)):
    return _outil(driver, None, "detail_regle", code=code)


# ---------- Copilote : question en français, réponse sourcée ----------
class MessageIn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class QuestionIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    historique: list[MessageIn] = Field(default=[], max_length=20)


class AppelOutilOut(BaseModel):
    nom: str
    arguments: dict
    resultat: dict | None
    erreur: str | None


class ReponseOut(BaseModel):
    reponse: str
    sources: list[str]
    outils: list[AppelOutilOut]
    modele: str
    jetons: int
    alertes: list[str]


@router.post("/copilote/question", response_model=ReponseOut, tags=["Copilote"])
def copilote_question(payload: QuestionIn, aujourdhui: date | None = None, driver: Driver = Depends(get_graphe),
                      chat: BaseChatModel = Depends(get_chat), schema: str | None = Depends(get_schema)):
    """Le LLM répond en appelant le graphe. `sources` liste ce que les outils ont réellement renvoyé."""
    executeur = Outils(driver, aujourdhui or date.today())
    with erreurs_llm(chat):
        r = repondre(payload.question, chat, outils_langchain(executeur, schema), executeur,
                     historique=[m.model_dump() for m in payload.historique], aujourdhui=executeur.aujourdhui)
    return ReponseOut(reponse=r.reponse, sources=r.sources, modele=r.modele, jetons=r.jetons, alertes=r.alertes,
                      outils=[AppelOutilOut(**vars(a)) for a in r.outils])
