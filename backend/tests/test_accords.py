"""Accords fournisseurs modifiables (renégociation) : base et graphe du copilote à jour ensemble."""
from datetime import date

import pytest

from app import routes_produits
from app.main import app
from app.routes_copilote import get_graphe


@pytest.fixture()
def synchro(client, monkeypatch):
    app.dependency_overrides[get_graphe] = lambda: None
    appels = []
    monkeypatch.setattr(routes_produits, "synchroniser_accords", lambda driver, db: appels.append(db))
    return appels


def _accord(client, fournisseur):
    return next(a for a in client.get("/api/accords?aujourdhui=2026-12-15").json() if a["fournisseur"] == fournisseur)


def test_renegocier_un_accord(client, synchro):
    a = _accord(client, "Millet Portes & Fenêtres")
    assert a["actif"] is False  # expiré dans le référentiel
    r = client.put(f"/api/accords/{a['id']}", json={"accord_actif": True, "remise_pct": 9,
                                                    "date_fin": "2027-06-30", "note": "Renégocié en décembre"})
    assert r.status_code == 200, r.text
    a = _accord(client, "Millet Portes & Fenêtres")
    assert a["actif"] is True and a["remise_pct"] == 9 and a["date_fin"] == "2027-06-30"
    assert len(synchro) == 1
    alertes = client.get("/api/alertes?aujourdhui=2026-12-15").json()
    assert not any("Millet" in x["titre"] for x in alertes)


@pytest.mark.parametrize("remise", [-1, 101])
def test_remise_hors_bornes_422(client, synchro, remise):
    a = _accord(client, "Deceuninck")
    assert client.put(f"/api/accords/{a['id']}", json={"accord_actif": True, "remise_pct": remise,
                                                       "date_fin": None, "note": ""}).status_code == 422


def test_accord_inconnu_404(client, synchro):
    assert client.put("/api/accords/9999", json={"accord_actif": True, "remise_pct": 5}).status_code == 404


def test_graphe_suit_l_accord(db, graphe):
    from sqlalchemy import select

    from app.graph.accords import synchroniser_accords
    from app.models import Accord, Fournisseur

    a = db.scalar(select(Accord).join(Fournisseur).where(Fournisseur.nom == "Deceuninck"))
    ancien = (a.remise_pct, a.date_fin)
    a.remise_pct, a.date_fin = 12.5, date(2027, 3, 31)
    db.flush()
    try:
        synchroniser_accords(graphe, db)
        records, _, _ = graphe.execute_query(
            "MATCH (:Fournisseur {nom: 'Deceuninck'})-[:A_NEGOCIE]->(x:Accord) RETURN x.remise_pct AS r, toString(x.date_fin) AS f")
        assert [(r["r"], r["f"]) for r in records] == [(12.5, "2027-03-31")]
    finally:
        a.remise_pct, a.date_fin = ancien
        db.flush()
        synchroniser_accords(graphe, db)
