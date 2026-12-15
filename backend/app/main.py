import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401  (enregistre les tables)
from .database import Base, SessionLocal, engine
from .routes import router
from .seed import seed_referentiel


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_referentiel(db)
    yield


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


@app.get("/api/health", tags=["Technique"])
def health():
    return {"status": "ok"}
