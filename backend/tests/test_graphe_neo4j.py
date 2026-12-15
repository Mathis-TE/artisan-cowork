"""Chargement réel dans Neo4j. Ignoré sauf si NEO4J_TEST_URI pointe vers une base jetable :
le test vide puis recharge le référentiel de cette base.

    NEO4J_TEST_URI=bolt://localhost:7687 python -m pytest -q tests/test_graphe_neo4j.py
"""
import os

import pytest

URI = os.getenv("NEO4J_TEST_URI")
pytestmark = pytest.mark.skipif(not URI, reason="NEO4J_TEST_URI non défini")


@pytest.fixture(scope="module")
def driver():
    from neo4j import GraphDatabase

    from app.graph.charger import charger, vider
    from app.graph.extraction import lire_referentiel

    pwd = os.getenv("NEO4J_TEST_PASSWORD")
    with GraphDatabase.driver(URI, auth=("neo4j", pwd) if pwd else None) as d:
        vider(d)
        charger(d, lire_referentiel())
        yield d


def _un(driver, requete, **params):
    records, _, _ = driver.execute_query(requete, **params)
    return records


def test_volumes(driver):
    from app.graph.charger import compter

    nb = compter(driver)
    assert nb["Produit"] == 14
    assert nb["Regle"] == 9
    assert nb["Accord"] == 5
    assert nb["FOURNI_PAR"] == 14
    assert nb["APPARTIENT_A"] == 14


def test_rechargement_idempotent(driver):
    from app.graph.charger import charger, compter
    from app.graph.extraction import lire_referentiel

    avant = compter(driver)
    charger(driver, lire_referentiel())
    assert compter(driver) == avant


def test_regles_candidates_pour_la_baie_alu(driver):
    """Le chemin produit -> catégorie -> famille <- règle existe, avec la source citée."""
    records = _un(driver, """
        MATCH (p:Produit {ref: 'KL-BAIE-ALU-02'})-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille)
              <-[:S_APPLIQUE_A]-(r:Regle)
        RETURN r.code AS code, r.taux_tva AS taux, r.source_reglementaire AS source ORDER BY code""")
    assert [(r["code"], r["taux"]) for r in records] == [("RGE-BAIE-02", 5.5), ("TVA-RENO-STD-05", 10.0)]
    assert records[0]["source"] == "Arrêté du 17 novembre 2020 modifié 2026"


def test_accord_fournisseur_et_date(driver):
    records = _un(driver, """
        MATCH (:Produit {ref: 'BOIS-FEN-MELEZE-13'})-[:FOURNI_PAR]->(f)-[:A_NEGOCIE]->(a:Accord)
        RETURN f.nom AS nom, a.actif AS actif, toString(a.date_fin) AS fin""")
    assert [dict(r) for r in records] == [{"nom": "Millet Portes & Fenêtres", "actif": False, "fin": "2026-06-30"}]
