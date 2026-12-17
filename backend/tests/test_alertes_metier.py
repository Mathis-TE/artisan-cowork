"""Alertes calculées depuis la base : factures scannées, devis sans réponse, dérives du planning."""
from datetime import date
from decimal import Decimal

from app.models import Devis, FactureFournisseur, FactureLigne, PlanningPose

JOUR = "2026-12-15"


def _alertes(client):
    r = client.get(f"/api/alertes?aujourdhui={JOUR}")
    assert r.status_code == 200
    return {a["id"]: a for a in r.json()}


def _facture(db, numero, **champs):
    base = dict(fournisseur_nom="Menuiz'Ouest", numero_facture=numero, date_facture=date(2026, 4, 27),
                total_ht=Decimal("1000"), tva_20=Decimal("200"), total_ttc=Decimal("1200"), statut_paiement="payee",
                mention_manuscrite="", calcul_juste=True, ecart_accord_pct=None, lignes=[])
    base.update(champs)
    db.add(FactureFournisseur(**base))
    db.commit()


def test_avoir_attendu(client, db):
    _facture(db, "FA5369", statut_paiement="avoir_attendu", mention_manuscrite="voir avoir")
    a = _alertes(client)["facture-avoir-FA5369"]
    assert a["module"] == "Factures" and a["severite"] == "moderee"
    assert "avoir attendu" in a["titre"] and "Menuiz'Ouest" in a["titre"]
    assert "voir avoir" in a["detail"]


def test_calcul_faux_critique(client, db):
    _facture(db, "FA1111", calcul_juste=False)
    a = _alertes(client)["facture-calcul-FA1111"]
    assert a["severite"] == "critique" and "pas passée en comptabilité" in a["detail"]


def test_ecart_de_tarif_au_dela_de_5_pct(client, db):
    _facture(db, "FA2222", ecart_accord_pct=12.4)
    _facture(db, "FA3333", ecart_accord_pct=3.0)
    alertes = _alertes(client)
    assert "+12,4 %" in alertes["facture-ecart-FA2222"]["titre"]
    assert "facture-ecart-FA3333" not in alertes


def test_ligne_hors_catalogue(client, db):
    _facture(db, "FA4444", lignes=[FactureLigne(ref_fournisseur_brute="VB-BOIS", designation="Volet battant bois",
                                                produit_ref_canonique=None, quantite=3, pu_ht_facture=Decimal("231.89"))])
    a = _alertes(client)["facture-hors-catalogue-FA4444"]
    assert a["severite"] == "info" and "VB-BOIS" in a["detail"]


def test_devis_sans_reponse_regroupes_en_une_alerte(client, db):
    for numero, emis, statut, remarque in [("D2026-101", date(2026, 11, 20), "envoye", ""),
                                           ("D2026-104", date(2026, 10, 1), "relance", ""),
                                           ("D2026-102", date(2026, 12, 10), "envoye", ""),
                                           ("D2026-103", date(2026, 11, 1), "signe", ""),
                                           ("D2026-105", date(2026, 9, 1), "en_attente", "statut absent du suivi")]:
        db.add(Devis(numero=numero, date_emission=emis, client="M. Test", statut=statut, remarque=remarque))
    db.commit()
    alertes = _alertes(client)
    a = alertes["devis-sans-reponse"]
    assert a["module"] == "Devis" and a["titre"] == "2 devis sans réponse depuis plus de 15 jours"
    assert a["detail"].index("D2026-104") < a["detail"].index("D2026-101")  # les plus anciens d'abord
    assert "D2026-102" not in a["detail"] and "D2026-105" not in a["detail"]
    t = alertes["devis-sans-statut"]
    assert t["severite"] == "info" and t["titre"] == "1 devis de l'ancien suivi sans statut" and "D2026-105" in t["detail"]


def test_derive_du_planning(client, db):
    for reel in (12, 12, 12):
        db.add(PlanningPose(ouvrage="Fenêtre bois 2 vantaux", heures_prevues=Decimal("10"), heures_reelles=Decimal(reel)))
    for reel in (10, 10, 10):
        db.add(PlanningPose(ouvrage="Volet roulant", heures_prevues=Decimal("10"), heures_reelles=Decimal(reel)))
    db.commit()
    alertes = _alertes(client)
    a = alertes["planning-Fenêtre bois 2 vantaux"]
    assert a["module"] == "Planning" and "+20,0 %" in a["titre"] and "3 poses" in a["detail"]
    assert "planning-Volet roulant" not in alertes
