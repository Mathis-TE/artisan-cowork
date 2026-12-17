"""Assemblage des objets de l'application (injection de dépendances FastAPI).

Chaque route reçoit un service déjà construit avec ses collaborateurs (session, graphe, fournisseurs d'IA).
Pour un test, on remplace un maillon avec `app.dependency_overrides[get_xxx] = ...` : aucun monkeypatch.
"""
from fastapi import Depends, Request
from neo4j import Driver
from sqlalchemy.orm import Session

from .database import get_db
from .domaines.referentiel.service import ServiceAccords, ServiceCatalogue
from .graph.synchro import SynchroGraphe


# ---------- Infrastructure ----------
def get_graphe(request: Request) -> Driver:
    """Driver Neo4j créé au démarrage (main.lifespan). Absent hors démarrage complet (tests) : None."""
    return getattr(request.app.state, "graphe", None)


def get_synchro(driver: Driver = Depends(get_graphe)) -> SynchroGraphe:
    return SynchroGraphe(driver)


# ---------- Services métier ----------
def service_catalogue(db: Session = Depends(get_db), synchro: SynchroGraphe = Depends(get_synchro)) -> ServiceCatalogue:
    return ServiceCatalogue(db, synchro)


def service_accords(db: Session = Depends(get_db), synchro: SynchroGraphe = Depends(get_synchro)) -> ServiceAccords:
    return ServiceAccords(db, synchro)
