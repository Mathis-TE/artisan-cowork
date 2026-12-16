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


def test_tva_rge_fenetre_inclut_reserve_sw(db):
    d = decider_tva("Fenêtres Alu", D("1.30"), _regles(db))
    assert (d.taux, d.code_regle) == (D("5.5"), "RGE-FEN-01")
    assert any("Sw >= 0.3" in r for r in d.reserves)
    # Au-dessus du seuil : repli 10 %, aucune réserve RGE
    d_non = decider_tva("Fenêtres Alu", D("1.31"), _regles(db))
    assert (d_non.taux, d_non.code_regle) == (D("10.0"), "TVA-RENO-STD-05")
    assert d_non.reserves == []


def test_tva_rge_baie_porte_seuils(db):
    regles = _regles(db)
    # RGE-BAIE-02 : <= 1.40
    assert decider_tva("Baies Vitrées", D("1.40"), regles).code_regle == "RGE-BAIE-02"
    assert decider_tva("Baies Vitrées", D("1.41"), regles).code_regle == "TVA-RENO-STD-05"
    # RGE-PORTE-03 : Ud <= 1.40
    d_porte = decider_tva("Portes d'entrée", D("1.40"), regles)
    assert (d_porte.taux, d_porte.code_regle) == (D("5.5"), "RGE-PORTE-03")
    d_porte_non = decider_tva("Portes d'entrée", D("1.41"), regles)
    assert (d_porte_non.taux, d_porte_non.code_regle) == (D("10.0"), "TVA-RENO-STD-05")


def test_tva_rge_volet_seuil_strict_0_22(db):
    regles = _regles(db)
    # RGE-VOLET-04 : Delta R > 0.22 STRICT (0.22 exact -> 10 %, 0.25 -> 5.5 %)
    d_strict = decider_tva("Volets Roulants", D("0.22"), regles)
    assert (d_strict.taux, d_strict.code_regle) == (D("10.0"), "TVA-RENO-STD-05")
    d_ok = decider_tva("Volets Roulants", D("0.25"), regles)
    assert (d_ok.taux, d_ok.code_regle) == (D("5.5"), "RGE-VOLET-04")


def test_majorations_depose_acces_centre(db):
    regles = _regles(db)
    depose = pricing.calculer_ligne(
        BAIE, 1, {"MAJ-CHNT-DEPOSE-07": D(str(regles["MAJ-CHNT-DEPOSE-07"].majoration_pose_pct))},
        D("5.5"), "RGE-BAIE-02",
    )
    assert depose.heures_totales == D("5.625")  # 4,5 h x 1,25
    assert depose.total_pose_ht == D("309.38")  # 5,625 x 55 = 309,375 -> 309,38

    centre = pricing.calculer_ligne(
        BAIE, 1, {"MAJ-CHNT-CENTRE-09": D(str(regles["MAJ-CHNT-CENTRE-09"].majoration_pose_pct))},
        D("5.5"), "RGE-BAIE-02",
    )
    assert centre.heures_totales == D("4.95")  # 4,5 h x 1,10
    assert centre.total_pose_ht == D("272.25")

    cumul = pricing.calculer_ligne(
        BAIE, 1, {
            "MAJ-CHNT-DEPOSE-07": D(str(regles["MAJ-CHNT-DEPOSE-07"].majoration_pose_pct)),
            "MAJ-CHNT-ACCES-08": D(str(regles["MAJ-CHNT-ACCES-08"].majoration_pose_pct)),
            "MAJ-CHNT-CENTRE-09": D(str(regles["MAJ-CHNT-CENTRE-09"].majoration_pose_pct)),
        },
        D("5.5"), "RGE-BAIE-02",
    )
    assert cumul.heures_totales == D("6.75")  # 4,5 h x 1,50 (25 + 15 + 10)
    assert cumul.total_pose_ht == D("371.25")


def test_marge_historique_bruno_remise_fournisseur_et_coef_manuel():
    assert pricing.MARGE_HISTORIQUE_BRUNO_PCT == D("38")
    assert pricing.COEF_MARGE_HISTORIQUE_BRUNO == D("1") / D("0.62")

    # Avec remise fournisseur K-Line 8 % : PU vente inchangé (achat brut x coef), achat net réduit, marge réelle augmentée
    l = pricing.calculer_ligne(BAIE, 1, {}, D("5.5"), "RGE-BAIE-02", remise_fournisseur_pct=D("8"))
    assert l.pu_vente_ht == D("1470.00")
    assert l.prix_achat_net_ht == D("901.60")  # 980 x 0,92
    assert l.coef_marge_applique == D("1.5")
    assert l.pu_vente_bruno_ht == D("1580.65")  # 980 / 0,62 = 1580,6451...
    assert l.taux_marge_reelle_pct == D("38.67")  # (1470 - 901,60) / 1470 x 100

    # Surcharge manuelle du coefficient de marge
    l_man = pricing.calculer_ligne(
        BAIE, 1, {}, D("5.5"), "RGE-BAIE-02", remise_fournisseur_pct=D("8"), coef_marge_manuel=D("1.60"),
    )
    assert l_man.coef_marge_applique == D("1.60")
    assert l_man.pu_vente_ht == D("1568.00")  # 980 x 1,60
    assert l_man.prix_achat_net_ht == D("901.60")
    assert l_man.taux_marge_reelle_pct == D("42.50")  # (1568 - 901,60) / 1568 x 100
