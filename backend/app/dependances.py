"""Assemblage des objets de l'application (injection de dépendances FastAPI).

Chaque route reçoit un service déjà construit avec ses collaborateurs (session, graphe, fournisseurs d'IA).
Pour un test, on remplace un maillon avec `app.dependency_overrides[get_xxx] = ...` : aucun monkeypatch.
"""
from functools import lru_cache

from fastapi import Depends, Request
from langchain_core.language_models import BaseChatModel
from neo4j import Driver
from sqlalchemy.orm import Session

from .copilote.llm import LLMNonConfigure, creer_chat, schema_graphe
from .database import get_db
from .domaines.affaires.assistant import AssistantDevis
from .domaines.affaires.service import ServiceAffaires, ServiceNotes
from .domaines.alertes.service import ServiceAlertes
from .domaines.alertes.sources import (AlertesAccords, AlertesAttestations, AlertesDevisEnAttente, AlertesFactures,
                                       AlertesPlanning)
from .domaines.comptabilite.service import ServiceComptabilite
from .domaines.copilote.service import ServiceCopilote, ServiceGraphe
from .domaines.devis.service import ServiceDevis
from .domaines.factures.service import ServiceFactures
from .domaines.planning.service import ServicePlanning
from .domaines.referentiel.service import ServiceAccords, ServiceCatalogue
from .graph.synchro import SynchroGraphe
from .ia.ocr import LecteurImage, lecteur_depuis_env
from .ia.transcription import Transcripteur, transcripteur_depuis_env
from .socle.erreurs import ServiceIndisponible
from .socle.fichiers import StockageFichiers


# ---------- Infrastructure ----------
def get_graphe(request: Request) -> Driver:
    """Driver Neo4j créé au démarrage (main.lifespan). Absent hors démarrage complet (tests) : None."""
    return getattr(request.app.state, "graphe", None)


def get_synchro(driver: Driver = Depends(get_graphe)) -> SynchroGraphe:
    """Synchronisation base -> graphe, utilisée par les services qui modifient le catalogue ou les accords."""
    return SynchroGraphe(driver)


@lru_cache
def chat_en_cache() -> BaseChatModel:
    """Le modèle du copilote, créé une fois (fournisseur choisi par LLM_FOURNISSEUR)."""
    return creer_chat()


def get_chat() -> BaseChatModel:
    """Le modèle du copilote, obligatoire : sans clé, la route répond 503 avec un message en français."""
    try:
        return chat_en_cache()
    except LLMNonConfigure as e:
        raise ServiceIndisponible(str(e)) from e


def chat_optionnel() -> BaseChatModel | None:
    """Le modèle du copilote, ou None s'il n'est pas configuré : l'extraction bascule alors sur le repli."""
    try:
        return chat_en_cache()
    except LLMNonConfigure:
        return None


def get_schema() -> str | None:
    """Schéma du graphe lu par LangChain : active l'outil de requête Cypher libre."""
    return schema_graphe()


def get_lecteur_image() -> LecteurImage:
    """OCR des photos et des scans (Qwen sur Groq), choisi selon les clés présentes."""
    return lecteur_depuis_env()


def get_transcripteur() -> Transcripteur:
    """Transcription des mémos vocaux (Whisper sur Groq), choisie selon les clés présentes."""
    return transcripteur_depuis_env()


def get_stockage() -> StockageFichiers:
    """Dossier où sont conservés les fichiers déposés (photos, vocaux, scans)."""
    return StockageFichiers.depuis_env()


# ---------- Services métier ----------
def service_catalogue(db: Session = Depends(get_db), synchro: SynchroGraphe = Depends(get_synchro)) -> ServiceCatalogue:
    return ServiceCatalogue(db, synchro)


def service_accords(db: Session = Depends(get_db), synchro: SynchroGraphe = Depends(get_synchro)) -> ServiceAccords:
    return ServiceAccords(db, synchro)


def service_devis(db: Session = Depends(get_db)) -> ServiceDevis:
    return ServiceDevis(db)


def service_alertes(db: Session = Depends(get_db)) -> ServiceAlertes:
    """L'ordre des sources est celui de la page Alertes & brief, à sévérité égale."""
    return ServiceAlertes([AlertesAccords(db), AlertesAttestations(db), AlertesFactures(db),
                           AlertesDevisEnAttente(db), AlertesPlanning(db)])


def service_affaires(db: Session = Depends(get_db)) -> ServiceAffaires:
    return ServiceAffaires(db)


def service_notes(db: Session = Depends(get_db), stockage: StockageFichiers = Depends(get_stockage),
                  lecteur: LecteurImage = Depends(get_lecteur_image),
                  transcripteur: Transcripteur = Depends(get_transcripteur)) -> ServiceNotes:
    return ServiceNotes(db, stockage, lecteur, transcripteur)


def assistant_devis(db: Session = Depends(get_db), chat: BaseChatModel | None = Depends(chat_optionnel)) -> AssistantDevis:
    return AssistantDevis(db, chat)


def service_planning(db: Session = Depends(get_db)) -> ServicePlanning:
    return ServicePlanning(db)


def service_comptabilite(db: Session = Depends(get_db)) -> ServiceComptabilite:
    return ServiceComptabilite(db)


def service_factures(db: Session = Depends(get_db), stockage: StockageFichiers = Depends(get_stockage),
                     lecteur: LecteurImage = Depends(get_lecteur_image),
                     chat: BaseChatModel | None = Depends(chat_optionnel)) -> ServiceFactures:
    return ServiceFactures(db, stockage, lecteur, chat)


def service_graphe(driver: Driver = Depends(get_graphe)) -> ServiceGraphe:
    return ServiceGraphe(driver)


def service_copilote(driver: Driver = Depends(get_graphe), chat: BaseChatModel = Depends(get_chat),
                     schema: str | None = Depends(get_schema)) -> ServiceCopilote:
    return ServiceCopilote(driver, chat, schema)
