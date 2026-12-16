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


# --- Requêtes utilisées comme outils par le copilote ----------------------------------------

from datetime import date  # noqa: E402

from app.graph.raisonnement import accords, catalogue, fiche_produit, regle  # noqa: E402

JOUR_DEMO = date(2026, 12, 15)


def test_catalogue_compact(graphe):
    c = catalogue(graphe)
    assert len(c) == 14
    baie = next(p for p in c if p["ref"] == "KL-BAIE-ALU-02")
    assert baie["famille"] == "Baie vitrée" and baie["fournisseur"] == "K-Line"


def test_fiche_produit_avec_eligibilite_et_accord(graphe):
    f = fiche_produit(graphe, "VR-SOLAIRE-BUB-08", JOUR_DEMO)
    assert f["produit"]["prix_vente_base_ht"] == 522.0
    assert [(e["regle"], e["eligible"]) for e in f["eligibilites"]] == [("RGE-VOLET-04", False)]
    assert f["accord"]["en_vigueur"] is True and f["accord"]["jours_restants"] == 16
    assert any("Grille_Tarifs_Fournisseurs" in s for s in f["sources"])


def test_fiche_produit_inconnu(graphe):
    with pytest.raises(KeyError):
        fiche_produit(graphe, "N-EXISTE-PAS", JOUR_DEMO)


def test_accords_en_vigueur_a_une_date(graphe):
    par_nom = {a["fournisseur"]: a for a in accords(graphe, JOUR_DEMO)}
    assert par_nom["K-Line"]["en_vigueur"] is True
    assert par_nom["Millet Portes & Fenêtres"]["en_vigueur"] is False
    # actif dans l'Excel mais date dépassée : plus en vigueur
    assert accords(graphe, date(2027, 1, 2))[0]["en_vigueur"] is False


def test_detail_d_une_regle(graphe):
    r = regle(graphe, "MAJ-CHNT-ACCES-08")
    assert r["majoration_pose_pct"] == 15.0
    assert r["declenchee_par"] == ["À partir du 2e étage sans ascenseur, ou accès difficile"]
    assert regle(graphe, "RGE-VOLET-04")["exige"] == [{"contexte": "Logement d'habitation achevé depuis plus de 2 ans", "origine": "deduit"}]


# --- Requête Cypher libre (outil LangChain de secours) : lecture seule --------------------------

def test_requete_cypher_lecture(graphe):
    from app.copilote.outils import Outils

    r = Outils(graphe, JOUR_DEMO).executer("requete_cypher", {
        "cypher": "MATCH (p:Produit)-[:FOURNI_PAR]->(:Fournisseur {nom: 'K-Line'}) RETURN p.ref AS ref ORDER BY ref"})
    assert [l["ref"] for l in r["lignes"]] == ["KL-BAIE-ALU-02", "KL-BAIE-GALAND-14", "KL-FEN-ALU-01", "KL-PORTE-ALU-03"]
    assert r["sources"][0].startswith("Graphe Neo4j · requête Cypher")


@pytest.mark.parametrize("cypher", [
    "MATCH (p:Produit) DETACH DELETE p",
    "MATCH (p:Produit) SET p.prix_achat_ht = 0 RETURN p",
    "CREATE (:Produit {ref: 'PIRATE'})",
    "MATCH (n) RETURN n; MATCH (n) DETACH DELETE n",
])
def test_requete_cypher_refuse_toute_ecriture(graphe, cypher):
    from app.copilote.outils import Outils

    with pytest.raises(ValueError):
        Outils(graphe, JOUR_DEMO).executer("requete_cypher", {"cypher": cypher})
    records, _, _ = graphe.execute_query("MATCH (p:Produit) RETURN count(p) AS n, min(p.prix_achat_ht) AS min")
    assert (records[0]["n"], records[0]["min"]) == (14, 210.0)


def test_requete_cypher_dates_serialisables(graphe):
    import json

    from app.copilote.outils import Outils

    r = Outils(graphe, JOUR_DEMO).executer("requete_cypher", {"cypher": "MATCH (a:Accord) RETURN a LIMIT 1"})
    json.dumps(r)  # pas d'objet neo4j.time.Date dans le résultat


def test_requete_cypher_vide_invite_a_verifier(graphe):
    from app.copilote.outils import Outils

    r = Outils(graphe, JOUR_DEMO).executer("requete_cypher", {
        "cypher": "MATCH (p:Produit) WHERE p.source_catalogue = 'K-Line' RETURN p.ref"})
    assert r["lignes"] == [] and "vérifie la requête" in r["message"]


def test_reference_inventee_l_erreur_donne_le_catalogue(graphe):
    """Un petit modèle invente une référence puis abandonne : l'erreur lui liste les vraies références."""
    from app.copilote.outils import Outils

    for outil, args in [("fiche_produit", {"ref": "KL-DRESSING-SUR-MESURE-01"}),
                        ("regle_tva", {"ref": "KL-DRESSING-SUR-MESURE-01", "contextes": ["logement_plus_2_ans"]})]:
        with pytest.raises(KeyError) as e:
            Outils(graphe, JOUR_DEMO).executer(outil, args)
        message = e.value.args[0]
        assert message.startswith("Produit inconnu du référentiel : KL-DRESSING-SUR-MESURE-01")
        assert "AGENC-DRESSING-10 = Dressing sur mesure" in message


def test_regle_inconnue_sans_catalogue(graphe):
    from app.copilote.outils import Outils

    with pytest.raises(KeyError) as e:
        Outils(graphe, JOUR_DEMO).executer("detail_regle", {"code": "RGE-TVA-01"})
    assert "Catalogue" not in e.value.args[0]
