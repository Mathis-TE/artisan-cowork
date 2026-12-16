"""Alertes sur les accords fournisseurs (issue #11)."""
from datetime import date
from types import SimpleNamespace

from app.engine.alerts import accord_en_vigueur, alerte_accord


def accord(fin, actif=True, interne=False, nom="Fournisseur"):
    return SimpleNamespace(date_fin=fin, accord_actif=actif, fournisseur=SimpleNamespace(nom=nom, interne=interne))


AUJ = date(2026, 12, 16)


def test_bornes_des_paliers():
    assert alerte_accord(accord(date(2026, 12, 23)), AUJ)["palier"] == "J-7"   # 7 jours
    assert alerte_accord(accord(date(2026, 12, 24)), AUJ)["palier"] == "J-30"  # 8 jours
    assert alerte_accord(accord(date(2027, 1, 15)), AUJ)["palier"] == "J-30"   # 30 jours
    assert alerte_accord(accord(date(2027, 1, 16)), AUJ)["palier"] == "J-60"   # 31 jours
    assert alerte_accord(accord(date(2027, 2, 14)), AUJ)["palier"] == "J-60"   # 60 jours
    assert alerte_accord(accord(date(2027, 2, 15)), AUJ) is None               # 61 jours


def test_severites():
    assert alerte_accord(accord(date(2026, 12, 20)), AUJ)["severite"] == "critique"
    assert alerte_accord(accord(date(2027, 1, 10)), AUJ)["severite"] == "moderee"
    assert alerte_accord(accord(date(2027, 2, 1)), AUJ)["severite"] == "info"


def test_accord_expire_ou_desactive():
    a = alerte_accord(accord(date(2026, 12, 1)), AUJ)
    assert (a["palier"], a["severite"], a["jours_restants"]) == ("expire", "critique", -15)
    assert alerte_accord(accord(date(2027, 6, 1), actif=False), AUJ)["palier"] == "expire"


def test_jour_d_echeance_encore_valable():
    assert alerte_accord(accord(AUJ), AUJ)["palier"] == "J-7"
    assert accord_en_vigueur(accord(AUJ), AUJ)


def test_fournisseur_interne_ignore_et_accord_sans_date():
    assert alerte_accord(accord(date(2026, 12, 1), interne=True), AUJ) is None
    assert alerte_accord(accord(None), AUJ)["palier"] == "sans_date"
    assert not accord_en_vigueur(accord(None), AUJ)


def test_api_alertes_triees_et_millet_en_critique(client):
    alertes = client.get("/api/alertes", params={"aujourdhui": "2026-12-16"}).json()
    assert alertes, "au moins une alerte attendue (accord Millet expiré)"
    assert all({"severite", "titre"} <= a.keys() for a in alertes)
    assert any("Millet" in a["titre"] and a["severite"] == "critique" for a in alertes)
