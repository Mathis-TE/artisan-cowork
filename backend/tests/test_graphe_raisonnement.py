"""Règles explicitées dans Neo4j : éligibilités dérivées et décision de TVA par le graphe.

Le graphe doit trancher exactement comme le moteur Python (app/engine/tva.py) sur tout le catalogue.
"""
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.engine.tva import decider_tva
from app.graph.raisonnement import contextes_depuis, majorations_pour, regle_tva
from app.models import Produit, Regle


def _paires(graphe, type_rel):
    records, _, _ = graphe.execute_query(
        f"MATCH (p:Produit)-[:{type_rel}]->(r:Regle) RETURN p.ref AS p, r.code AS r ORDER BY p")
    return {(x["p"], x["r"]) for x in records}


def test_eligibilites_derivees(graphe):
    eligibles = _paires(graphe, "ELIGIBLE_A")
    assert len(eligibles) == 11
    assert ("KL-BAIE-ALU-02", "RGE-BAIE-02") in eligibles  # Uw 1,40 <= 1,40 : égalité acceptée
    assert _paires(graphe, "NON_ELIGIBLE_A") == {("VR-SOLAIRE-BUB-08", "RGE-VOLET-04")}  # 0,22 n'est pas > 0,22


def test_reserve_sw_portee_par_l_eligibilite(graphe):
    records, _, _ = graphe.execute_query(
        "MATCH (:Produit {ref: 'KL-FEN-ALU-01'})-[e:ELIGIBLE_A]->(:Regle {code: 'RGE-FEN-01'}) RETURN e.reserves AS r")
    assert any("Sw" in r for r in records[0]["r"])


def test_exemple_du_kit_fenetre_logement_ancien(graphe):
    d = regle_tva(graphe, "KL-FEN-ALU-01", {"logement_plus_2_ans"})
    assert (d.code, d.taux_tva) == ("RGE-FEN-01", 5.5)
    assert "CGI Art. 278-0 bis A" in " ".join(d.sources)
    assert any("Uw" in j and "1.3" in j for j in d.justification)


def test_volet_solaire_retombe_a_10_pct_avec_la_raison(graphe):
    d = regle_tva(graphe, "VR-SOLAIRE-BUB-08", {"logement_plus_2_ans"})
    assert (d.code, d.taux_tva) == ("TVA-RENO-STD-05", 10.0)
    assert any("RGE-VOLET-04" in j for j in d.justification)


def test_contexte_inconnu_pas_de_reponse_devinee(graphe):
    assert regle_tva(graphe, "KL-FEN-ALU-01", set()) is None


def test_produit_inconnu(graphe):
    with pytest.raises(KeyError):
        regle_tva(graphe, "N-EXISTE-PAS", {"logement_plus_2_ans"})


def test_majorations_par_contrainte(graphe):
    m = majorations_pour(graphe, {"etage_sans_ascenseur", "depose_totale"})
    assert {(x["code"], x["majoration_pose_pct"]) for x in m} == {("MAJ-CHNT-ACCES-08", 15.0), ("MAJ-CHNT-DEPOSE-07", 25.0)}


@pytest.mark.parametrize("plus_2_ans,local_pro", [(True, False), (False, False), (True, True)])
def test_le_graphe_tranche_comme_le_moteur(graphe, db, plus_2_ans, local_pro):
    regles = {r.code: r for r in db.scalars(select(Regle))}
    for p in db.scalars(select(Produit)):
        attendu = decider_tva(p.categorie, Decimal(str(p.uw)) if p.uw is not None else None, regles, plus_2_ans, local_pro)
        d = regle_tva(graphe, p.ref, contextes_depuis(plus_2_ans, local_pro))
        assert (d.code, Decimal(str(d.taux_tva))) == (attendu.code_regle, attendu.taux), p.ref
