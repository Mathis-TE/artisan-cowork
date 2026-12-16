"""Modules métier repris de Daryl : comptabilité (CSV cabinet), planning des poses, factures fournisseurs scannées."""
from datetime import date
from decimal import Decimal

import pytest

from app import routes_affaires, routes_metier
from app.main import app
from app.models import PlanningPose
from app.routes_affaires import chat_optionnel
from app.seed import chemin_referentiel
from app.services.factures import FactureExtraite, LigneFacture
from app.services.ingestion import parser_csv_compta, seed_metier

DOSSIER_DATA = chemin_referentiel().parent

CSV = (
    "# DONNÉES FICTIVES\n"
    "JournalCode;EcritureDate;CompteNum;CompteLib;PieceRef;EcritureLib;Debit;Credit\n"
    "VE;20261022;706000;Prestations;F2026-001;Fact M. Le Goff;;7525,08\n"
    "BQ;20261125;512000;Banque;REL5;VIR CLIENT;5000,00;\n"
    "AC;20260628;607000;Achats;FA7499;FENETRALU;3000,00;\n"
).encode("latin-1")


def test_parser_csv_compta_latin1():
    ve, bq, ac = parser_csv_compta(CSV)
    assert ve["journal"] == "VE" and ve["sens"] == "entree" and ve["client_ou_tiers"] == "M. Le Goff"
    assert ve["montant_ht"] == 7525.08 and ve["date_operation"] == date(2026, 10, 22)
    assert bq["sens"] == "entree" and bq["montant_ht"] == 5000.0
    assert ac["sens"] == "sortie" and ac["client_ou_tiers"] == "FenêtrAlu SAS"
    assert ac["taux_tva"] == 20.0 and ac["montant_tva"] == 600.0


def test_planning_ecarts_et_sav(client, db):
    db.add(PlanningPose(semaine="S12", jour="Lundi", equipe="Équipe A", client_nom="M. Dupont", adresse="Angers",
                        ouvrage="Baie alu", heures_prevues=Decimal("4.5"), heures_reelles=Decimal("6.0"),
                        note_incident="reprise SAV"))
    db.commit()
    p = client.get("/api/crm/planning").json()
    assert p["resume"]["total_poses"] == 1
    assert p["resume"]["ecart_total_heures"] == 1.5
    assert p["resume"]["nb_incidents_sav"] == 1
    assert p["par_ouvrage"][0]["ouvrage"] == "Baie alu"


def test_import_csv_compta_et_synthese(client, db):
    db.add(PlanningPose(semaine="S42", jour="Mardi", equipe="Équipe B", client_nom="M. Le Goff", adresse="",
                        ouvrage="Fenêtres", heures_prevues=Decimal("10.0"), heures_reelles=Decimal("12.0")))
    db.commit()
    r = client.post("/api/comptabilite/import-csv", files={"fichier": ("export.csv", CSV, "text/csv")})
    assert r.status_code == 200, r.text
    imp = r.json()["import"]
    assert imp["lignes_importees"] == 3 and imp["total_facture_ht"] == 7525.08
    # second import du même fichier : tout est reconnu comme doublon
    assert client.post("/api/comptabilite/import-csv", files={"fichier": ("e.csv", CSV, "text/csv")}).json()["import"][
        "doublons_ignores"] == 3

    s = client.get("/api/comptabilite/synthese").json()
    assert s["tva_collectee"] == round(7525.08 * 0.10, 2) and s["tva_deductible"] == 600.0
    assert s["totaux"]["reste_a_encaisser"] == round(7525.08 - 5000, 2)
    (marge,) = s["marges_chantiers"]
    assert marge["client"] == "M. Le Goff" and marge["heures_reelles"] == 12.0 and marge["cout_mo_reelle"] == 660.0


def test_import_csv_vide_400(client):
    assert client.post("/api/comptabilite/import-csv", files={"fichier": ("e.csv", b"", "text/csv")}).status_code == 400


@pytest.mark.skipif(not (DOSSIER_DATA / "02-Comptabilite").is_dir(), reason="data/ absent")
def test_synthese_compta_apres_seed(client, db):
    stats = seed_metier(db, DOSSIER_DATA)
    assert stats["mouvements_comptables"] > 10 and stats["poses"] > 5
    assert seed_metier(db, DOSSIER_DATA) == {"mouvements_comptables": 0, "poses": 0, "devis_historiques": 0}  # idempotent
    s = client.get("/api/comptabilite/synthese").json()
    assert s["nb_mouvements"] == stats["mouvements_comptables"] and s["totaux"]["facture_ht"] > 0
    assert client.get("/api/crm/planning").json()["resume"]["total_poses"] == stats["poses"]


# ---------- Factures scannées : OCR (simulé) puis lecture structurée par le LLM (simulé) ----------
def _facture(numero="FA4288", pu=394.97, total=2369.82):
    return FactureExtraite(
        fournisseur="KPRO", numero_facture=numero, date_facture="27/01/2026", mention_manuscrite="payé le 12/02",
        lignes=[LigneFacture(ref_fournisseur_brute="FENPVC2V", designation="Fenêtre PVC 2 vantaux", quantite=6,
                             pu_ht=pu)],
        total_ht=total, tva=round(total * 0.2, 2), total_ttc=round(total * 1.2, 2),
    )


class FauxChat:
    def __init__(self, resultat):
        self.resultat = resultat

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        assert "FENPVC2V" in prompt  # le texte OCR est bien transmis
        return self.resultat


@pytest.fixture()
def scanner(client, monkeypatch, tmp_path):
    monkeypatch.setattr(routes_metier, "lire_image", lambda c, m: "KPRO ... FENPVC2V Fenêtre PVC 2 vantaux 6 394,97")
    monkeypatch.setattr(routes_affaires, "dossier_uploads", lambda: tmp_path)

    def scanner(facture):
        app.dependency_overrides[chat_optionnel] = lambda: FauxChat(facture)
        try:
            return client.post("/api/factures-fournisseurs/scanner", files={"fichier": ("scan.jpg", b"\xff\xd8", "image/jpeg")})
        finally:
            app.dependency_overrides.pop(chat_optionnel, None)

    return scanner


def test_scan_facture_calcul_juste(scanner, client):
    r = scanner(_facture())
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["fournisseur_nom"] == "KPRO Menuiseries" and f["numero_facture"] == "FA4288"
    assert f["calcul_juste"] is True and f["statut_paiement"] == "payee"
    (ligne,) = f["lignes"]
    assert ligne["produit_ref_canonique"] == "PVC-FEN-CONF-04"
    assert ligne["ecart_accord_ht"] is not None
    assert [x["numero_facture"] for x in client.get("/api/factures-fournisseurs").json()] == ["FA4288"]


def test_scan_calcul_faux_signale(scanner):
    assert scanner(_facture(total=9999.0)).json()["calcul_juste"] is False


def test_scan_meme_numero_met_a_jour(scanner, client):
    scanner(_facture())
    r = scanner(_facture(pu=400.0, total=2400.0))
    assert r.status_code == 201
    (f,) = client.get("/api/factures-fournisseurs").json()
    assert f["total_ht"] == 2400.0 and f["lignes"][0]["pu_ht_facture"] == 400.0


def test_scan_sans_copilote_503(client, monkeypatch, tmp_path):
    monkeypatch.setattr(routes_metier, "lire_image", lambda c, m: "texte")
    monkeypatch.setattr(routes_affaires, "dossier_uploads", lambda: tmp_path)
    app.dependency_overrides[chat_optionnel] = lambda: None
    try:
        r = client.post("/api/factures-fournisseurs/scanner", files={"fichier": ("s.jpg", b"\xff", "image/jpeg")})
    finally:
        app.dependency_overrides.pop(chat_optionnel, None)
    assert r.status_code == 503


# ---------- Factures scannées -> comptabilité ----------
def _achats_ac(db, piece):
    from sqlalchemy import select

    from app.models import MouvementComptable
    return list(db.scalars(select(MouvementComptable).where(MouvementComptable.piece_ref == piece)))


def test_facture_scannee_passe_en_comptabilite(scanner, client, db):
    avant = client.get("/api/comptabilite/synthese").json()
    f = scanner(_facture()).json()
    assert f["comptabilisee"] == "scan" and f["dans_compta"] is True
    (m,) = _achats_ac(db, "FA4288")
    assert m.journal == "AC" and m.sens == "sortie" and m.source_import == "scan"
    assert m.date_operation == date(2026, 1, 27) and float(m.montant_ht) == 2369.82
    apres = client.get("/api/comptabilite/synthese").json()
    assert round(apres["totaux"]["achats_ht"] - avant["totaux"]["achats_ht"], 2) == 2369.82
    assert round(apres["tva_deductible"] - avant["tva_deductible"], 2) == 473.96


def test_rescan_met_a_jour_l_ecriture_sans_doublon(scanner, db):
    scanner(_facture())
    scanner(_facture(pu=400.0, total=2400.0))
    (m,) = _achats_ac(db, "FA4288")
    assert float(m.montant_ht) == 2400.0


def test_calcul_faux_pas_passe_en_comptabilite(scanner, db):
    f = scanner(_facture(total=9999.0)).json()
    assert f["comptabilisee"] is None and f["dans_compta"] is False
    assert _achats_ac(db, "FA4288") == []


def test_facture_deja_dans_l_export_pas_de_doublon(scanner, client, db):
    csv = CSV.replace(b"FA7499", b"FA4288")
    client.post("/api/comptabilite/import-csv", files={"fichier": ("export.csv", csv, "text/csv")})
    f = scanner(_facture()).json()
    assert f["comptabilisee"] == "export"
    (m,) = _achats_ac(db, "FA4288")
    assert m.source_import != "scan"


def test_export_du_cabinet_remplace_l_ecriture_du_scan(scanner, client, db):
    scanner(_facture())
    csv = CSV.replace(b"FA7499", b"FA4288")
    client.post("/api/comptabilite/import-csv", files={"fichier": ("export.csv", csv, "text/csv")})
    (m,) = _achats_ac(db, "FA4288")
    assert m.source_import == "export.csv" and float(m.montant_ht) == 3000.0
    (f,) = client.get("/api/factures-fournisseurs").json()
    assert f["comptabilisee"] == "export"
