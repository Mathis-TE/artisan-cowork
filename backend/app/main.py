"""Point d'entrée de l'API : création de l'application, démarrage (base, imports, graphe) et routes par domaine."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import ServiceUnavailable

from . import models  # noqa: F401  (enregistre les tables)
from .database import Base, SessionLocal, ajouter_colonnes_manquantes, engine, normaliser_statuts
from .domaines.affaires.routes import router as routes_affaires
from .domaines.alertes.routes import router as routes_alertes
from .domaines.auth.routes import router as routes_auth
from .domaines.comptabilite.routes import router as routes_comptabilite
from .domaines.copilote.routes import router as routes_copilote
from .domaines.devis.routes import router as routes_devis
from .domaines.factures.routes import router as routes_factures
from .domaines.planning.routes import router as routes_planning
from .domaines.referentiel.routes import router as routes_referentiel
from .graph.connexion import creer_driver
from .graph.synchro import SynchroGraphe
from .routes_vocal import router as routes_vocal
from .imports.chargement import ChargementInitial
from .socle.authentification import LimiteurTentatives, NOM_COOKIE, lire_jeton, protection_active, verifier_configuration
from .socle.erreurs import installer_gestionnaires

ROUTES = (routes_auth, routes_referentiel, routes_devis, routes_affaires, routes_planning, routes_comptabilite, routes_factures,
          routes_alertes, routes_copilote, routes_vocal)


@asynccontextmanager
async def demarrage(app: FastAPI):
    """Démarrage et arrêt de l'API, dans cet ordre :

    1. vérifie la configuration de la connexion (mot de passe sans secret = refus de démarrer) ;
    2. crée les tables, ajoute les colonnes nouvelles et réécrit les anciens statuts ;
    3. importe une seule fois les fichiers de Bruno (`data/`) dans une base vide ;
    4. ouvre le driver Neo4j et réaligne le graphe sur le catalogue de la base.
    """
    verifier_configuration()
    Base.metadata.create_all(engine)
    ajouter_colonnes_manquantes(engine)
    normaliser_statuts(engine)  # anciens statuts de devis (« perdu », « à refaire ») réécrits
    normaliser_statuts(engine)
    with SessionLocal() as db:
        ChargementInitial(db).executer()
    # le driver ne se connecte qu'à la première requête : l'API démarre même si Neo4j est absent
    app.state.graphe = creer_driver()
    with SessionLocal() as db:  # la base fait foi pour le catalogue : le graphe est réaligné sur elle
        SynchroGraphe(app.state.graphe).au_demarrage(db)
    yield
    app.state.graphe.close()


# Ouvertes sans session : la santé (sonde de l'hébergeur) et la connexion elle-même.
CHEMINS_OUVERTS = ("/api/health", "/api/auth/")


async def exiger_session(request: Request, suite):
    """Toute route /api demande une session dès qu'un mot de passe est configuré (même une route inconnue :
    401 plutôt que 404, rien n'est révélé)."""
    chemin = request.url.path
    if (protection_active() and request.method != "OPTIONS" and chemin.startswith("/api")
            and not chemin.startswith(CHEMINS_OUVERTS) and lire_jeton(request.cookies.get(NOM_COOKIE)) is None):
        return JSONResponse(status_code=401, content={"detail": "Connexion requise."})
    return await suite(request)


def graphe_injoignable(request: Request, exc: ServiceUnavailable) -> JSONResponse:
    """Neo4j absent ou en pause (AuraDB) : 503 avec un message lisible, au lieu d'une erreur 500."""
    return JSONResponse(status_code=503, content={"detail": "Graphe de connaissances (Neo4j) injoignable."})


def creer_application() -> FastAPI:
    """Construit l'application : CORS (front en développement), contrôle de session, gestion des erreurs métier,
    puis les routes de chaque domaine sous /api.
    """
    app = FastAPI(
        title="Copilote Ateliers Michel — API",
        version="0.1.0",
        description="API REST du copilote. Tous les calculs de prix sont faits par le moteur déterministe "
                    "(jamais par un LLM).",
        lifespan=demarrage,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(exiger_session)
    app.state.limiteur = LimiteurTentatives()
    installer_gestionnaires(app)
    app.add_exception_handler(ServiceUnavailable, graphe_injoignable)
    for routes in ROUTES:
        app.include_router(routes, prefix="/api")

    @app.get("/api/health", tags=["Technique"])
    def health():
        return {"status": "ok"}

    return app


app = creer_application()
