"""Outils du graphe (réponses déterministes et sourcées) et questions en français au copilote."""
from datetime import date

from langchain_core.language_models import BaseChatModel
from neo4j import Driver

from ... import schemas
from ...copilote.agent import repondre
from ...copilote.outils import Outils, outils_langchain
from ...socle.erreurs import DonneeInvalide, ErreurServiceExterne, Introuvable, QuotaAtteint, ServiceIndisponible


class ServiceGraphe:
    """Appelle un outil du graphe sans LLM et traduit ses erreurs en erreurs métier (404, 422)."""
    def __init__(self, driver: Driver):
        self.driver = driver

    def outil(self, nom: str, jour: date | None = None, **arguments) -> dict:
        """Résultat de l'outil `nom`, avec ses sources."""
        try:
            return Outils(self.driver, jour or date.today()).executer(nom, arguments)
        except KeyError as e:
            raise Introuvable(e.args[0]) from e
        except ValueError as e:
            raise DonneeInvalide(str(e)) from e


class ServiceCopilote:
    """Le LLM répond en appelant le graphe ; `sources` liste ce que les outils ont réellement renvoyé."""

    def __init__(self, driver: Driver, chat: BaseChatModel, schema: str | None):
        self.driver = driver
        self.chat = chat
        self.schema = schema

    def question(self, entree: schemas.QuestionIn, jour: date) -> schemas.ReponseOut:
        """Répond à une question de Bruno. Les erreurs connues des fournisseurs de LLM (quota, modèle absent)
        deviennent un message clair.
        """
        executeur = Outils(self.driver, jour)
        try:
            r = repondre(entree.question, self.chat, outils_langchain(executeur, self.schema), executeur,
                         historique=[m.model_dump() for m in entree.historique], aujourdhui=executeur.aujourdhui)
        except Exception as e:
            traduite = self.traduire(e)
            if traduite is e:
                raise
            raise traduite from e
        return schemas.ReponseOut(reponse=r.reponse, sources=r.sources, modele=r.modele, jetons=r.jetons,
                                  alertes=r.alertes, outils=[schemas.AppelOutilOut(**vars(a)) for a in r.outils])

    def traduire(self, e: Exception) -> Exception:
        """Erreurs des fournisseurs de LLM -> message en français pour Bruno. Toute autre erreur est renvoyée telle quelle."""
        import groq
        import httpx
        import ollama

        if isinstance(e, groq.RateLimitError):
            return QuotaAtteint("Quota du LLM atteint (offre gratuite Groq) : réessayez dans une minute.")
        if isinstance(e, groq.APIError):
            return ErreurServiceExterne(f"Le LLM a renvoyé une erreur : {e.message}")
        if isinstance(e, httpx.ConnectError):
            return ServiceIndisponible("Modèle local injoignable : lancez Ollama (voir OLLAMA_URL).")
        if isinstance(e, ollama.ResponseError):
            if e.status_code == 404:
                return ServiceIndisponible(f"Modèle local absent : lancez « ollama pull {getattr(self.chat, 'model', '')} ».")
            return ErreurServiceExterne(f"Le LLM a renvoyé une erreur : {e.error}")
        return e
