"""Import unique du tableur « SUIVI DEVIS 2026 » : l'historique de Bruno entre dans la plateforme."""
from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import Devis
from app.imports.referentiel import chemin_referentiel
from app.imports.suivi_devis import date_suivi, importer_suivi_devis, montant, numero_canonique, statut_suivi

SUIVI = chemin_referentiel().parent / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"


def test_nettoyage_des_cellules():
    assert numero_canonique("D2") == "D2026-002" and numero_canonique("2026/7") == "D2026-007"
    assert date_suivi("11/10") == date(2026, 10, 11) and date_suivi("17-10-26") == date(2026, 10, 17)
    assert montant("8 330€") == 8330.0 and montant("2910") == 2910.0
    assert statut_suivi("ok") == ("signe", 0) and statut_suivi("relancé 2x") == ("relance", 2)
    assert statut_suivi(None) == ("en_attente", 0)


@pytest.mark.skipif(not SUIVI.exists(), reason="data/ absent")
def test_import_du_suivi(client, db):
    r = importer_suivi_devis(db, SUIVI)
    assert r["importes"] >= 80
    d = db.scalar(select(Devis).where(Devis.numero == "D2026-001"))
    assert d.client == "Mme Pasquier" and float(d.total_ht) == 7920 and d.statut == "signe"
    assert d.origine == "suivi_excel" and d.valide_par_bruno and d.lignes == []
    d2 = db.scalar(select(Devis).where(Devis.numero == "D2026-002"))
    assert d2.date_emission == date(2026, 10, 11) and d2.nb_relances == 1 and "3e étage" in d2.remarque
    assert importer_suivi_devis(db, SUIVI)["importes"] == 0  # une seule fois
    nouveau = client.post("/api/devis", json={"client": "M. Neuf", "objet": "x",
                                              "pre_devis": {"lignes": [{"ref_produit": "PVC-FEN-CONF-04", "quantite": 1}]}})
    plus_grand = max(int(n.split("-")[1]) for n in db.scalars(select(Devis.numero).where(Devis.origine == "suivi_excel")))
    assert nouveau.json()["numero"] == f"D2026-{plus_grand + 1:03d}"  # la numérotation continue après l'historique
    assert client.get("/api/devis").json()[0]["origine"] in ("application", "suivi_excel")
    assert db.scalar(select(func.count()).select_from(Devis)) == r["importes"] + 1


@pytest.mark.skipif(not SUIVI.exists(), reason="data/ absent")
def test_le_demarrage_importe_l_historique_une_seule_fois(db):
    from app.imports.metier import seed_metier

    assert seed_metier(db, chemin_referentiel().parent)["devis_historiques"] >= 80
    assert seed_metier(db, chemin_referentiel().parent)["devis_historiques"] == 0
