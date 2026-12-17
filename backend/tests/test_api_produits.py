"""Catalogue modifiable par Bruno : la base fait foi, le graphe est resynchronisé à chaque changement."""
import pytest

from app.dependances import get_synchro
from app.graph.synchro import SynchroGraphe
from app.main import app

NOUVEAU = {"ref": "PVC-FEN-TEST-99", "fournisseur": "Deceuninck", "categorie": "Fenêtres PVC",
           "designation": "Fenêtre PVC test", "dimensions": "100 × 120", "prix_achat_ht": 300, "coef_marge": 1.5,
           "temps_pose_h": 3, "taux_horaire_pose": 55, "uw": 1.1, "source": "Saisie de Bruno"}


class SynchroEspion(SynchroGraphe):
    """Note chaque synchronisation au lieu d'écrire dans Neo4j ; `en_panne` simule un graphe injoignable."""

    def __init__(self, en_panne: bool = False):
        super().__init__(driver=None)
        self.appels: list[str] = []
        self.en_panne = en_panne

    def produits(self, db):
        if self.en_panne:
            raise RuntimeError("Neo4j injoignable")
        self.appels.append("produits")

    def accords(self, db):
        self.appels.append("accords")


@pytest.fixture()
def synchro(client):
    espion = SynchroEspion()
    app.dependency_overrides[get_synchro] = lambda: espion
    return espion.appels


def test_choix_du_formulaire(client):
    c = client.get("/api/referentiel/choix").json()
    assert "Fenêtres PVC" in c["categories"] and "Deceuninck" in c["fournisseurs"]


def test_ajout_puis_chiffrage_par_le_moteur(client, synchro):
    r = client.post("/api/produits", json=NOUVEAU)
    assert r.status_code == 201, r.text
    assert r.json()["ref"] == "PVC-FEN-TEST-99" and r.json()["fournisseur"] == "Deceuninck"
    assert len(synchro) == 1
    assert "PVC-FEN-TEST-99" in [p["ref"] for p in client.get("/api/produits").json()]
    calc = client.post("/api/pre-devis/calculer", json={"lignes": [{"ref_produit": "PVC-FEN-TEST-99", "quantite": 2}]})
    assert calc.status_code == 200 and float(calc.json()["lignes"][0]["pu_vente_ht"]) == 450.0


def test_reference_existante_409(client, synchro):
    r = client.post("/api/produits", json={**NOUVEAU, "ref": "PVC-FEN-CONF-04"})
    assert r.status_code == 409 and synchro == []


@pytest.mark.parametrize("champ,valeur", [("categorie", "Pergolas"), ("fournisseur", "Inconnu SA"),
                                          ("prix_achat_ht", 0), ("ref", "  ")])
def test_valeurs_refusees_422(client, synchro, champ, valeur):
    assert client.post("/api/produits", json={**NOUVEAU, champ: valeur}).status_code == 422
    assert synchro == []


def test_modification(client, synchro):
    corps = {k: v for k, v in NOUVEAU.items() if k != "ref"}
    r = client.put("/api/produits/PVC-FEN-CONF-04", json={**corps, "prix_achat_ht": 999})
    assert r.status_code == 200 and float(r.json()["prix_achat_ht"]) == 999
    (p,) = [p for p in client.get("/api/produits").json() if p["ref"] == "PVC-FEN-CONF-04"]
    assert float(p["prix_achat_ht"]) == 999 and len(synchro) == 1


def test_modification_inconnue_404(client, synchro):
    corps = {k: v for k, v in NOUVEAU.items() if k != "ref"}
    assert client.put("/api/produits/NEXISTE-PAS", json=corps).status_code == 404


def test_suppression(client, synchro):
    client.post("/api/produits", json=NOUVEAU)
    assert client.delete("/api/produits/PVC-FEN-TEST-99").status_code == 204
    assert "PVC-FEN-TEST-99" not in [p["ref"] for p in client.get("/api/produits").json()]
    assert len(synchro) == 2


def test_suppression_d_un_produit_deja_devise_409(client, synchro):
    client.post("/api/devis", json={"client": "M. Test", "objet": "x",
                                    "pre_devis": {"lignes": [{"ref_produit": "PVC-FEN-CONF-04", "quantite": 1}]}})
    r = client.delete("/api/produits/PVC-FEN-CONF-04")
    assert r.status_code == 409 and "devis" in r.json()["detail"]


def test_graphe_indisponible_annule_la_modification(client):
    app.dependency_overrides[get_synchro] = lambda: SynchroEspion(en_panne=True)
    r = client.post("/api/produits", json=NOUVEAU)
    assert r.status_code == 503 and "annulée" in r.json()["detail"]
    assert "PVC-FEN-TEST-99" not in [p["ref"] for p in client.get("/api/produits").json()]


def test_synchronisation_au_demarrage_tolere_un_graphe_absent(db):
    class GrapheAbsent:
        def execute_query(self, *a, **k):
            raise RuntimeError("Neo4j injoignable")

    assert SynchroGraphe(GrapheAbsent()).au_demarrage(db) is False
