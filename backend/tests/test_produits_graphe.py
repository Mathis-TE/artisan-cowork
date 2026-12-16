"""Synchronisation du catalogue (base -> graphe) : nœud, relations et éligibilité RGE recalculée. Neo4j requis."""
from decimal import Decimal

import pytest
from sqlalchemy import inspect, select

from app.graph.produits import synchroniser_produits
from app.models import Fournisseur, Produit

REF = "PVC-FEN-TEST-98"


def _voisins(graphe):
    records, _, _ = graphe.execute_query(
        "MATCH (p:Produit {ref: $ref}) OPTIONAL MATCH (p)-[r]->(n) "
        "RETURN p.designation AS designation, p.source_referentiel AS source, "
        "collect([type(r), coalesce(n.code, n.nom)]) AS liens", ref=REF)
    return records[0] if records else None


@pytest.fixture()
def produit(db, graphe):
    f = db.scalar(select(Fournisseur).where(Fournisseur.nom == "Deceuninck"))
    p = Produit(ref=REF, fournisseur_id=f.id, categorie="Fenêtres PVC", designation="Fenêtre test",
                dimensions="100 × 120", prix_achat_ht=Decimal("300"), coef_marge=Decimal("1.5"),
                temps_pose_h=Decimal("3"), taux_horaire_pose=Decimal("55"), uw=Decimal("1.1"), source="Saisie")
    db.add(p)
    db.flush()
    yield p
    if inspect(p).persistent:
        db.delete(p)
        db.flush()
    synchroniser_produits(graphe, db)  # le graphe partagé revient à l'état du référentiel


def test_ajout_relie_et_rend_eligible(graphe, db, produit):
    synchroniser_produits(graphe, db)
    v = _voisins(graphe)
    assert v["designation"] == "Fenêtre test" and v["source"] == "Saisi dans l'application"
    liens = {tuple(x) for x in v["liens"]}
    assert ("APPARTIENT_A", "Fenêtres PVC") in liens and ("FOURNI_PAR", "Deceuninck") in liens
    assert ("ELIGIBLE_A", "RGE-FEN-01") in liens


def test_modification_recalcule_l_eligibilite(graphe, db, produit):
    produit.uw = Decimal("2.0")
    db.flush()
    synchroniser_produits(graphe, db)
    liens = {tuple(x) for x in _voisins(graphe)["liens"]}
    assert ("NON_ELIGIBLE_A", "RGE-FEN-01") in liens and ("ELIGIBLE_A", "RGE-FEN-01") not in liens


def test_suppression_retire_le_noeud(graphe, db, produit):
    synchroniser_produits(graphe, db)
    db.delete(produit)
    db.flush()
    synchroniser_produits(graphe, db)
    assert _voisins(graphe) is None


def test_produit_du_referentiel_garde_sa_source(graphe, db):
    synchroniser_produits(graphe, db)
    records, _, _ = graphe.execute_query(
        "MATCH (p:Produit {ref: 'PVC-FEN-CONF-04'}) RETURN p.source_referentiel AS s")
    assert "Grille_Tarifs_Fournisseurs" in records[0]["s"]
