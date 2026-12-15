from decimal import Decimal as D

from app.engine import pricing
from app.engine.tva import decider_tva
from app.models import Regle
from sqlalchemy import select

BAIE = pricing.ProduitCalc("KL-BAIE-ALU-02", D("980"), D("1.5"), D("4.5"), D("55"))


def test_prix_vente_et_pose_sans_majoration():
    l = pricing.calculer_ligne(BAIE, 1, {}, D("5.5"), "RGE-BAIE-02")
    assert l.pu_vente_ht == D("1470.00")
    assert l.total_pose_ht == D("247.50")


def test_majoration_acces_difficile_15_pct():
    l = pricing.calculer_ligne(BAIE, 1, {"MAJ-CHNT-ACCES-08": D("15")}, D("5.5"), "RGE-BAIE-02")
    assert l.heures_totales == D("5.175")
    assert l.total_pose_ht == D("284.63")  # 5,175 h x 55 = 284,625 -> arrondi au centime supérieur


def test_majorations_cumulees():
    l = pricing.calculer_ligne(BAIE, 2, {"A": D("25"), "B": D("15")}, D("10"), "X")
    assert l.heures_totales == D("12.6")  # 9 h x 1,40


def test_totaux_ventiles_par_taux():
    a = pricing.calculer_ligne(BAIE, 1, {}, D("5.5"), "RGE-BAIE-02")
    b = pricing.calculer_ligne(BAIE, 1, {}, D("20"), "TVA-NEUF-AGENC-06")
    t = pricing.totaux([a, b])
    assert t["total_ht"] == D("3435.00")
    assert [x["montant"] for x in t["tva"]] == [D("94.46"), D("343.50")]  # 1717,50 x 5,5 % = 94,4625 ; x 20 %
    assert t["total_ttc"] == D("3872.96")
    assert [x["taux"] for x in t["tva"]] == [D("5.5"), D("20")]


def _regles(db):
    return {r.code: r for r in db.scalars(select(Regle))}


def test_tva_rge_baie_eligible(db):
    d = decider_tva("Baies Vitrées", D("1.40"), _regles(db))
    assert (d.taux, d.code_regle) == (D("5.5"), "RGE-BAIE-02")


def test_tva_fenetre_au_dessus_du_seuil_passe_a_10(db):
    d = decider_tva("Fenêtres PVC", D("1.31"), _regles(db))
    assert (d.taux, d.code_regle) == (D("10.0"), "TVA-RENO-STD-05")


def test_tva_local_pro_et_agencement_20(db):
    assert decider_tva("Baies Vitrées", D("1.40"), _regles(db), local_pro=True).taux == D("20")
    assert decider_tva("Agencement sur mesure", None, _regles(db)).taux == D("20")
    assert decider_tva("Fenêtres Alu", D("1.30"), _regles(db), logement_plus_2ans=False).taux == D("20")
