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
