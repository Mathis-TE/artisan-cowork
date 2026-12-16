import os
from contextlib import asynccontextmanager

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import ServiceUnavailable

from . import models  # noqa: F401  (enregistre les tables)
from .database import Base, SessionLocal, ajouter_colonnes_manquantes, engine, normaliser_statuts
from .graph.connexion import creer_driver
from .routes import router
from .routes_copilote import router as router_copilote
from .routes_metier import router as router_metier
from .routes_vocal import router as router_vocal
from .seed import seed_referentiel
from .services.ingestion import seed_donnees_metier


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ajouter_colonnes_manquantes(engine)
    normaliser_statuts(engine)
    with SessionLocal() as db:
        seed_referentiel(db)
        if os.getenv("DISABLE_DEMO_SEED") != "1":
            seed_donnees_metier(db)
    # le driver ne se connecte qu'à la première requête : l'API démarre même si Neo4j est absent
    app.state.graphe = creer_driver()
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
app.include_router(router, prefix="/api")
app.include_router(router_copilote, prefix="/api")
app.include_router(router_metier, prefix="/api")
app.include_router(router_vocal, prefix="/api")


@app.exception_handler(ServiceUnavailable)
def graphe_injoignable(request: Request, exc: ServiceUnavailable):
    return JSONResponse(status_code=503, content={"detail": "Graphe de connaissances (Neo4j) injoignable."})


@app.get("/api/health", tags=["Technique"])
def health():
    return {"status": "ok"}
