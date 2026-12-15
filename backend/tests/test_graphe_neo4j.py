"""Chargement réel dans Neo4j (fixture `graphe` de conftest.py, ignorée sans NEO4J_TEST_URI)."""
import pytest


@pytest.fixture(scope="module")
def driver(graphe):
    return graphe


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
