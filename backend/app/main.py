import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import ServiceUnavailable

from . import models  # noqa: F401  (enregistre les tables)
from .database import Base, SessionLocal, ajouter_colonnes_manquantes, engine
from .graph.connexion import creer_driver
from .domaines.alertes.routes import router as router_alertes
from .domaines.devis.routes import router as router_devis
from .domaines.referentiel.routes import router as router_referentiel
from .graph.synchro import SynchroGraphe
from .routes_affaires import router as router_affaires
from .routes_metier import router as router_metier
from .routes_copilote import router as router_copilote
from .seed import chemin_referentiel, seed_referentiel
from .seed_affaires import seed_affaires
from .socle.erreurs import installer_gestionnaires
from .services.ingestion import seed_metier


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ajouter_colonnes_manquantes(engine)
    with SessionLocal() as db:
        seed_referentiel(db)
        seed_affaires(db)
        try:
            seed_metier(db, chemin_referentiel().parent)
        except FileNotFoundError:
            pass
    # le driver ne se connecte qu'à la première requête : l'API démarre même si Neo4j est absent
    app.state.graphe = creer_driver()
    with SessionLocal() as db:  # la base fait foi pour le catalogue : le graphe est réaligné sur elle
        SynchroGraphe(app.state.graphe).au_demarrage(db)
    yield
    app.state.graphe.close()


app = FastAPI(
    title="Copilote Ateliers Michel — API",
    version="0.1.0",
    description="API REST du copilote. Tous les calculs de prix sont faits par le moteur déterministe (jamais par un LLM).",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
installer_gestionnaires(app)
app.include_router(router_copilote, prefix="/api")
app.include_router(router_affaires, prefix="/api")
app.include_router(router_metier, prefix="/api")
app.include_router(router_referentiel, prefix="/api")
app.include_router(router_devis, prefix="/api")
app.include_router(router_alertes, prefix="/api")


@app.exception_handler(ServiceUnavailable)
def graphe_injoignable(request: Request, exc: ServiceUnavailable):
    return JSONResponse(status_code=503, content={"detail": "Graphe de connaissances (Neo4j) injoignable."})


@app.get("/api/health", tags=["Technique"])
def health():
    return {"status": "ok"}
