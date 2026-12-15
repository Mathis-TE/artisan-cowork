"""Extraction du référentiel Excel vers le modèle du graphe (sans Neo4j)."""
import pytest

from app.graph.extraction import lire_referentiel, parser_seuil
from app.graph.ontologie import FAMILLE_PAR_CATEGORIE, GRANDEUR_PAR_FAMILLE


@pytest.fixture(scope="module")
def ref():
    return lire_referentiel()


def test_volumes_annonces_par_le_kit(ref):
    assert len(ref.produits) == 14
    assert len(ref.regles) == 9
    assert len(ref.accords) == 5


def test_fournisseurs_dedoublonnes_et_atelier_interne(ref):
    noms = {f["nom"] for f in ref.fournisseurs}
    assert noms == {"K-Line", "Deceuninck", "Atelier Michel", "Bubendorff", "Somfy / Bubendorff", "Millet Portes & Fenêtres"}
    atelier = next(f for f in ref.fournisseurs if f["nom"] == "Atelier Michel")
    assert atelier["interne"] is True


def test_produit_converti_en_nombres_et_source_citee(ref):
    baie = next(p for p in ref.produits if p["ref"] == "KL-BAIE-ALU-02")
    assert baie["prix_achat_ht"] == 980.0
    assert baie["prix_vente_base_ht"] == 1470.0
    assert baie["temps_pose_h"] == 4.5
    assert baie["coef_thermique"] == 1.40
    assert baie["grandeur_thermique"] == "Uw"
    assert baie["source_catalogue"] == "Tarif K-Line 2025 p.78"
    assert baie["source_referentiel"].endswith("Grille_Tarifs_Fournisseurs › ligne 3")


def test_grandeur_thermique_depend_de_la_famille(ref):
    par_ref = {p["ref"]: p for p in ref.produits}
    assert par_ref["KL-PORTE-ALU-03"]["grandeur_thermique"] == "Ud"
    assert par_ref["VR-SOLAIRE-BUB-08"]["grandeur_thermique"] == "DeltaR"
    assert par_ref["VR-SOLAIRE-BUB-08"]["coef_thermique"] == 0.22
    assert par_ref["AGENC-DRESSING-10"]["grandeur_thermique"] is None
    assert par_ref["AGENC-DRESSING-10"]["coef_thermique"] is None


def test_chaque_categorie_rattachee_a_une_famille(ref):
    assert {c["nom"] for c in ref.categories} == set(FAMILLE_PAR_CATEGORIE)
    assert {f["nom"] for f in ref.familles} == set(GRANDEUR_PAR_FAMILLE)


@pytest.mark.parametrize("texte,attendu", [
    ("<= 1.30 W/m²K", ("Uw", "<=", 1.30)),
    ("Ud <= 1.40 W/m²K", ("Ud", "<=", 1.40)),
    ("Delta R > 0.22 m²K/W", ("DeltaR", ">", 0.22)),
    ("Non requis", None),
    ("N/A", None),
])
def test_parser_seuil(texte, attendu):
    assert parser_seuil(texte) == attendu


def test_types_de_regles_et_taux(ref):
    par_code = {r["code"]: r for r in ref.regles}
    assert par_code["RGE-FEN-01"]["type"] == "eligibilite_rge"
    assert par_code["RGE-FEN-01"]["taux_tva"] == 5.5
    assert par_code["TVA-RENO-STD-05"]["type"] == "tva"
    assert par_code["TVA-RENO-STD-05"]["taux_tva"] == 10.0
    maj = par_code["MAJ-CHNT-ACCES-08"]
    assert maj["type"] == "majoration"
    assert maj["majoration_pose_pct"] == 15.0
    # une majoration ne fixe pas la TVA : le 5,5 % de l'Excel est gardé en brut, pas comme taux
    assert maj["taux_tva"] is None
    assert maj["taux_tva_source"] == "5,5%"


def test_regle_rge_sappuie_sur_la_grandeur_de_sa_famille(ref):
    """Le seuil d'une règle d'éligibilité porte sur la même grandeur que les produits qu'elle vise."""
    for regle in (r for r in ref.regles if r["type"] == "eligibilite_rge"):
        cibles = [a["famille"] for a in ref.applications if a["code"] == regle["code"]]
        assert cibles, regle["code"]
        for famille in cibles:
            assert regle["seuil_grandeur"] == GRANDEUR_PAR_FAMILLE[famille], regle["code"]


def test_regles_appliquees_aux_familles(ref):
    app = {(a["code"], a["famille"]) for a in ref.applications}
    assert ("RGE-FEN-01", "Fenêtre") in app
    assert ("RGE-BAIE-02", "Baie vitrée") in app
    assert ("TVA-NEUF-AGENC-06", "Agencement") in app
    assert ("TVA-RENO-STD-05", "Volet") in app
    assert not any(code.startswith("MAJ-") for code, _ in app)


def test_accords(ref):
    millet = next(a for a in ref.accords if a["fournisseur"] == "Millet Portes & Fenêtres")
    assert millet["actif"] is False
    assert str(millet["date_fin"]) == "2026-06-30"
    kline = next(a for a in ref.accords if a["fournisseur"] == "K-Line")
    assert kline["remise_pct"] == 8.0
    assert kline["id"] == "ACC-K-Line-2026-12-31"
