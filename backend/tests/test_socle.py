"""Socle commun : les erreurs métier deviennent des réponses HTTP, le dépôt de base signale l'absence."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models import Produit
from app.socle.depot import Depot
from app.socle.erreurs import Conflit, FichierRefuse, Introuvable, installer_gestionnaires


def test_une_erreur_metier_devient_une_reponse_http_en_francais():
    app = FastAPI()
    installer_gestionnaires(app)

    @app.get("/conflit")
    def conflit():
        raise Conflit("Devis envoyé : il ne se modifie plus.")

    @app.get("/fichier")
    def fichier():
        raise FichierRefuse("Fichier trop lourd (maximum 10 Mo).", 413)

    client = TestClient(app)
    r = client.get("/conflit")
    assert (r.status_code, r.json()) == (409, {"detail": "Devis envoyé : il ne se modifie plus."})
    assert client.get("/fichier").status_code == 413


class DepotProduitsTest(Depot[Produit]):
    modele = Produit
    libelle = "Produit"


def test_le_depot_trouve_ou_leve_introuvable(db):
    depot = DepotProduitsTest(db)
    assert depot.trouver("KL-BAIE-ALU-02").ref == "KL-BAIE-ALU-02"
    assert depot.trouver("INCONNU") is None
    with pytest.raises(Introuvable, match="Produit introuvable : INCONNU"):
        depot.obtenir("INCONNU")


def test_le_service_d_alertes_assemble_ses_sources_et_met_les_critiques_en_tete():
    from datetime import date

    from app.domaines.alertes.service import ServiceAlertes
    from app.domaines.alertes.sources import SourceAlertes
    from app.schemas import AlerteOut

    class Fixe(SourceAlertes):
        def __init__(self, *severites):
            self.severites = severites

        def alertes(self, jour):
            return [AlerteOut(id=f"{s}-{i}", severite=s, module="Test", titre="t", detail="d", source="s")
                    for i, s in enumerate(self.severites)]

    alertes = ServiceAlertes([Fixe("info", "moderee"), Fixe("critique")]).lister(date(2026, 12, 15))
    assert [a.severite for a in alertes] == ["critique", "moderee", "info"]


def test_la_numerotation_suit_le_plus_grand_numero_de_l_annee(db):
    from datetime import date

    from app.domaines.devis.depots import DepotDevis
    from app.domaines.devis.service import Numerotation
    from app.models import Devis

    numerotation = Numerotation(DepotDevis(db))
    assert numerotation.prochain(2031) == "D2031-101"
    db.add_all([Devis(numero=n, date_emission=date(2031, 1, 1), client="X") for n in ("D2031-105", "D2031-OLD")])
    db.flush()
    assert numerotation.prochain(2031) == "D2031-106"
