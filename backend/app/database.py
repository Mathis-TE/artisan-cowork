"""Connexion à la base SQLite (SQLAlchemy) et petites mises à niveau du schéma au démarrage.

La base est un fichier SQLite : `backend/data/app.db` en local, `/app/data/app.db` dans le volume Docker ou
Railway (variable DATABASE_URL). Il n'y a pas d'outil de migration : `main.demarrage` crée les tables manquantes,
puis `ajouter_colonnes_manquantes` et `normaliser_statuts` remettent une base existante au niveau du code.
"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'data' / 'app.db'}")

if DATABASE_URL.startswith("sqlite:///"):
    Path(DATABASE_URL.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Classe mère de tous les modèles SQLAlchemy (voir models.py)."""
    pass


def ajouter_colonnes_manquantes(eng=None) -> None:
    """create_all ne modifie pas une table existante : ajoute les colonnes apparues depuis
    (base SQLite déjà remplie dans le volume Docker). Pas d'outil de migration pour un MVP."""
    from sqlalchemy import inspect, text

    eng = eng or engine
    insp = inspect(eng)
    with eng.begin() as cx:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existantes = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existantes:
                    continue
                defaut = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                sql_defaut = "" if defaut is None else f" DEFAULT {int(defaut) if isinstance(defaut, bool) else repr(defaut)}"
                cx.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(eng.dialect)}{sql_defaut}'))


# Anciens statuts -> statuts actuels (« perdu » renommé « refusé », « à refaire » ramené au brouillon).
STATUTS_RENOMMES = {"perdu": "refuse", "a_refaire": "brouillon", "non_renseigne": "en_attente"}


def normaliser_statuts(eng=None) -> None:
    """Réécrit les statuts d'une base existante : sinon l'API refuserait de les renvoyer."""
    from sqlalchemy import inspect, text

    eng = eng or engine
    if not inspect(eng).has_table("devis"):
        return
    with eng.begin() as cx:
        for ancien, nouveau in STATUTS_RENOMMES.items():
            cx.execute(text("UPDATE devis SET statut = :n WHERE statut = :a"), {"n": nouveau, "a": ancien})


def get_db():
    """Dépendance FastAPI : une session par requête, refermée à la fin même en cas d'erreur."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
