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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
