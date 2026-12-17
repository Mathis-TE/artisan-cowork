import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.imports.referentiel import seed_referentiel


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        seed_referentiel(s)
        yield s


@pytest.fixture()
def stockage(tmp_path):
    """Les fichiers déposés pendant un test vont dans un dossier temporaire."""
    from app.dependances import get_stockage
    from app.socle.fichiers import StockageFichiers

    app.dependency_overrides[get_stockage] = lambda: StockageFichiers(tmp_path)
    return tmp_path


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def graphe():
    """Neo4j jetable rechargé depuis l'Excel. Ignoré sauf si NEO4J_TEST_URI est défini :
    NEO4J_TEST_URI=bolt://localhost:7687 python -m pytest -q
    """
    import os

    uri = os.getenv("NEO4J_TEST_URI")
    if not uri:
        pytest.skip("NEO4J_TEST_URI non défini")
    from neo4j import GraphDatabase

    from app.graph.charger import charger, vider
    from app.graph.extraction import lire_referentiel

    pwd = os.getenv("NEO4J_TEST_PASSWORD")
    with GraphDatabase.driver(uri, auth=("neo4j", pwd) if pwd else None) as d:
        vider(d)
        charger(d, lire_referentiel())
        yield d
