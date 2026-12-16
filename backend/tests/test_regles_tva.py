"""Non-régression des 9 règles du référentiel, une par une (CDC §5.2, issue #10).

Chaque test nomme la règle qu'il couvre. Les seuils viennent du référentiel Excel chargé en base,
jamais d'une valeur recopiée dans le code.
"""
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.engine import pricing
from app.engine.tva import decider_tva, seuil_numerique
from app.models import Regle


@pytest.fixture()
def regles(db):
    return {r.code: r for r in db.scalars(select(Regle))}


def test_les_9_regles_sont_chargees(regles):
    assert sorted(regles) == sorted([
        "RGE-FEN-01", "RGE-BAIE-02", "RGE-PORTE-03", "RGE-VOLET-04", "TVA-RENO-STD-05",
        "TVA-NEUF-AGENC-06", "MAJ-CHNT-DEPOSE-07", "MAJ-CHNT-ACCES-08", "MAJ-CHNT-CENTRE-09",
    ])


# --- RGE-FEN-01 : fenêtres, Uw <= 1,30 -> 5,5 %
@pytest.mark.parametrize("categorie", ["Fenêtres Alu", "Fenêtres PVC", "Fenêtres Bois"])
def test_rge_fen_01_seuil_inclus(regles, categorie):
    d = decider_tva(categorie, D("1.30"), regles)
    assert (d.taux, d.code_regle) == (D("5.5"), "RGE-FEN-01")


def test_rge_fen_01_au_dessus_du_seuil(regles):
    assert decider_tva("Fenêtres Alu", D("1.31"), regles).code_regle == "TVA-RENO-STD-05"


# --- RGE-BAIE-02 : baies, Uw <= 1,40 -> 5,5 %
def test_rge_baie_02(regles):
    assert decider_tva("Baies Vitrées", D("1.40"), regles).code_regle == "RGE-BAIE-02"
    assert decider_tva("Baies Vitrées", D("1.41"), regles).taux == D("10")


# --- RGE-PORTE-03 : portes d'entrée, Ud <= 1,40 -> 5,5 %
def test_rge_porte_03(regles):
    d = decider_tva("Portes d'entrée", D("1.10"), regles)
    assert (d.taux, d.code_regle) == (D("5.5"), "RGE-PORTE-03")
    assert decider_tva("Portes d'entrée", D("1.50"), regles).code_regle == "TVA-RENO-STD-05"


# --- RGE-VOLET-04 : volets, ΔR > 0,22 (strict) -> 5,5 %
def test_rge_volet_04_cas_strict(regles):
    # VR-SOLAIRE-BUB-08 : ΔR = 0,22 -> NON éligible (le seuil est strict)
    assert decider_tva("Volets Roulants", D("0.22"), regles).code_regle == "TVA-RENO-STD-05"
    # VR-ELEC-SOMFY-09 : ΔR = 0,25 -> éligible
    d = decider_tva("Volets Roulants", D("0.25"), regles)
    assert (d.taux, d.code_regle) == (D("5.5"), "RGE-VOLET-04")


# --- TVA-RENO-STD-05 : rénovation sans performance connue -> 10 %
def test_tva_reno_std_05_sans_valeur_thermique(regles):
    d = decider_tva("Fenêtres PVC", None, regles)
    assert (d.taux, d.code_regle) == (D("10"), "TVA-RENO-STD-05")


# --- TVA-NEUF-AGENC-06 : agencement, local pro, logement < 2 ans -> 20 %
def test_tva_neuf_agenc_06(regles):
    for d in (
        decider_tva("Agencement sur mesure", None, regles),
        decider_tva("Fenêtres Alu", D("1.20"), regles, local_pro=True),
        decider_tva("Volets Roulants", D("0.30"), regles, logement_plus_2ans=False),
    ):
        assert (d.taux, d.code_regle) == (D("20"), "TVA-NEUF-AGENC-06")


# --- MAJ-CHNT-07 / 08 / 09 : majorations du temps de pose
@pytest.mark.parametrize(("code", "pct"), [
    ("MAJ-CHNT-DEPOSE-07", D("25")),
    ("MAJ-CHNT-ACCES-08", D("15")),
    ("MAJ-CHNT-CENTRE-09", D("10")),
])
def test_majorations_chantier(regles, code, pct):
    assert D(str(regles[code].majoration_pose_pct)) == pct
    p = pricing.ProduitCalc("X", D("100"), D("1.5"), D("2"), D("50"))
    ligne = pricing.calculer_ligne(p, 1, {code: pct}, D("10"), "TVA-RENO-STD-05")
    assert ligne.heures_totales == D("2") * (1 + pct / 100)


def test_seuils_lus_dans_le_referentiel():
    assert seuil_numerique("<= 1.30 W/m²K") == ("<=", D("1.30"))
    assert seuil_numerique("Ud <= 1.40 W/m²K") == ("<=", D("1.40"))
    assert seuil_numerique("Delta R > 0.22 m²K/W") == (">", D("0.22"))
    assert seuil_numerique("Non requis") is None


def test_arrondi_au_centime():
    assert pricing.arrondi(D("284.625")) == D("284.63")
    assert pricing.arrondi(D("94.4625")) == D("94.46")
