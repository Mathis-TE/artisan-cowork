"""Tests métier : 12+ tables SQL, ingestion CSV latin-1, NER notes, OCR factures, CRM, compta/TVA, Neo4j Alias."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import inspect

from app.copilote.extracteur import extraire_note_deterministe
from app.database import Base
from app.graph.extraction import lire_referentiel
from app.graph.ontologie import ALIAS_PRODUITS, FOURNISSEURS_EXTERNES, VERSION, resoudre_alias_produit
from app.models import PlanningPose
from app.services.ingestion import dossier_data, parser_csv_compta

DATA_DIR = dossier_data()

CATALOGUE_TEST = [
    {"ref": "KL-FEN-ALU-01", "categorie": "Fenêtres Alu", "designation": "Fenêtre 2 vantaux alu"},
    {"ref": "KL-BAIE-ALU-02", "categorie": "Baies Vitrées", "designation": "Baie coulissante alu 240"},
    {"ref": "KL-PORTE-ALU-03", "categorie": "Portes d'entrée", "designation": "Porte d'entrée alu"},
    {"ref": "PVC-FEN-CONF-04", "categorie": "Fenêtres PVC", "designation": "Fenêtre PVC 2 vantaux"},
    {"ref": "PVC-PORTE-FEN-05", "categorie": "Fenêtres PVC", "designation": "Porte-fenêtre PVC"},
    {"ref": "BOIS-FEN-CHENE-06", "categorie": "Fenêtres Bois", "designation": "Fenêtre bois chêne"},
    {"ref": "BOIS-PORTE-MASSIF-07", "categorie": "Portes d'entrée", "designation": "Porte d'entrée bois"},
    {"ref": "VR-SOLAIRE-BUB-08", "categorie": "Volets Roulants", "designation": "Volet roulant solaire"},
    {"ref": "VR-ELEC-SOMFY-09", "categorie": "Volets Roulants", "designation": "Volet roulant électrique Somfy"},
    {"ref": "AGENC-DRESSING-10", "categorie": "Agencement sur mesure", "designation": "Dressing sur mesure"},
    {"ref": "AGENC-BIBLIO-12", "categorie": "Agencement sur mesure", "designation": "Bibliothèque murale"},
    {"ref": "BOIS-FEN-MELEZE-13", "categorie": "Fenêtres Bois", "designation": "Fenêtre bois Mélèze"},
    {"ref": "KL-BAIE-GALAND-14", "categorie": "Baies Vitrées", "designation": "Baie alu galandage"},
    {"ref": "PVC-OSCILLO-015", "categorie": "Fenêtres PVC", "designation": "Fenêtre 1v PVC"},
]


def test_douze_tables_sql_creees(db):
    tables = set(inspect(db.bind).get_table_names())
    attendues = {
        "fournisseurs",
        "accords_fournisseurs",
        "produits_referentiel",
        "regles",
        "clients",
        "chantiers",
        "notes_chantier",
        "devis",
        "devis_lignes",
        "planning_poses",
        "factures_fournisseurs",
        "factures_lignes",
        "mouvements_comptables",
    }
    assert attendues.issubset(tables)
    assert len(Base.metadata.tables) >= 12


def test_parser_csv_compta_latin1():
    echantillon = (
        "# DONNÉES FICTIVES\n"
        "JournalCode;EcritureDate;CompteNum;CompteLib;PieceRef;EcritureLib;Debit;Credit\n"
        "VE;20261022;706000;Prestations de services;F2026-001;Fact M. Le Goff;;7525,08\n"
        "BQ;20261125;512000;Banque;REL5;VIR CLIENT;2518,08;\n"
        "AC;20260628;607000;Achats marchandises;FA7499;FENETRALU;5478,11;\n"
    ).encode("latin-1")

    lignes = parser_csv_compta(echantillon)
    assert len(lignes) == 3

    ve, bq, ac = lignes
    assert ve["journal"] == "VE" and ve["sens"] == "entree"
    assert ve["client_ou_tiers"] == "M. Le Goff"
    assert ve["montant_ht"] == 7525.08
    assert ve["date_operation"] == date(2026, 10, 22)

    assert bq["journal"] == "BQ" and bq["sens"] == "entree"
    assert bq["montant_ht"] == 2518.08

    assert ac["journal"] == "AC" and ac["sens"] == "sortie"
    assert ac["client_ou_tiers"] == "FenêtrAlu SAS"
    assert ac["montant_ht"] == 5478.11
    assert ac["taux_tva"] == 20.0
    assert ac["montant_tva"] == round(5478.11 * 0.20, 2)


def test_extraire_notes_deterministe_sur_les_4_notes_reelles():
    notes_dir = DATA_DIR / "05-Notes-de-chantier"
    n1 = extraire_note_deterministe((notes_dir / "note_01.txt").read_text(encoding="utf-8"), CATALOGUE_TEST)
    assert n1["client"] == "Gaudin"
    assert n1["annee_construction"] == 1978
    assert n1["logement_plus_2ans"] is True
    assert "depose_totale" in n1["contraintes"]
    assert "etage_sans_ascenseur" in n1["contraintes"]
    refs_n1 = {o["ref_produit"]: o["quantite"] for o in n1["ouvrages"]}
    assert refs_n1 == {"KL-BAIE-ALU-02": 1, "PVC-FEN-CONF-04": 1, "VR-ELEC-SOMFY-09": 3}
    assert n1["statut_suggere"] == "pre_devis"

    n2 = extraire_note_deterministe((notes_dir / "note_02.txt").read_text(encoding="utf-8"), CATALOGUE_TEST)
    assert n2["client"] == "Pasquier"
    assert n2["etage"] == 3
    assert "etage_sans_ascenseur" in n2["contraintes"]
    assert n2["budget_cible_ttc"] == 6000.0
    assert any("cintr" in h.lower() for h in n2["hors_catalogue"])
    assert n2["statut_suggere"] == "incomplete"

    n3 = extraire_note_deterministe((notes_dir / "note_03.txt").read_text(encoding="utf-8"), CATALOGUE_TEST)
    assert n3["client"] == "SCI Tilleuls"
    assert n3["mixte_local_pro"] is True
    assert n3["facturation_echelonnee"] is True
    refs_n3 = {o["ref_produit"]: o["quantite"] for o in n3["ouvrages"]}
    assert refs_n3["KL-FEN-ALU-01"] == 12
    assert refs_n3["KL-PORTE-ALU-03"] == 6
    assert n3["statut_suggere"] == "incomplete"

    n4 = extraire_note_deterministe((notes_dir / "note_04.txt").read_text(encoding="utf-8"), CATALOGUE_TEST)
    assert n4["client"] == "Rouxel"
    assert n4["source_type"] == "vocal"
    assert any(o["ref_produit"] == "KL-PORTE-ALU-03" for o in n4["ouvrages"])
    assert any("battants" in h.lower() for h in n4["hors_catalogue"])


def test_api_notes_chantier_et_chaine_vers_pre_devis(client):
    contenu = (
        "visite Gaudin 14/10\n"
        "salon : baie 240 alu RAL 7016 remplace ancienne bois, dépose ok\n"
        "cuisine fenetre 2v pvc blanc\n"
        "maison 1978\n"
        "3 VR élec, motorisation somfy\n"
        "attention accès jardin étroit"
    )
    r = client.post("/api/notes-chantier", json={"contenu_brut": contenu, "utiliser_llm": False})
    assert r.status_code == 201
    body = r.json()
    assert body["note"]["client_nom"] == "Gaudin"
    assert body["pre_devis_propose"] is not None

    # Le payload proposé par le NER passe directement dans le moteur déterministe /api/pre-devis/calculer
    calc = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json=body["pre_devis_propose"])
    assert calc.status_code == 200
    assert float(calc.json()["total_ttc"]) > 0

    note_id = body["note"]["id"]
    reanalyse = client.post(f"/api/notes-chantier/{note_id}/analyser", params={"utiliser_llm": False})
    assert reanalyse.status_code == 200
    assert reanalyse.json()["entites"]["client"] == "Gaudin"

    liste = client.get("/api/notes-chantier")
    assert liste.status_code == 200
    assert liste.json()["compteurs"]["total"] == 1


def test_api_crm_dashboard_clients_et_planning(client, db):
    client.post("/api/devis", json={
        "client": "M. Dupont",
        "ville": "Angers",
        "objet": "Baie alu",
        "pre_devis": {"lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]},
    })
    db.add(PlanningPose(
        semaine="S12", jour="Lundi", equipe="Équipe A", client_nom="M. Dupont",
        adresse="Angers", ouvrage="Baie alu", heures_prevues=Decimal("4.5"),
        heures_reelles=Decimal("6.0"), note_incident="reprise SAV",
    ))
    db.commit()

    dash = client.get("/api/crm/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert d["devis_total"] >= 1
    assert "pipeline" in d and "notes_compteurs" in d

    plan = client.get("/api/crm/planning")
    assert plan.status_code == 200
    p = plan.json()
    assert p["resume"]["total_poses"] == 1
    assert p["resume"]["ecart_total_heures"] == 1.5
    assert p["resume"]["nb_incidents_sav"] == 1


def test_api_import_csv_compta_et_synthese_tva_marges(client, db):
    db.add(PlanningPose(
        semaine="S42", jour="Mardi", equipe="Équipe B", client_nom="M. Le Goff",
        adresse="Montreuil-Juigné", ouvrage="Fenêtres", heures_prevues=Decimal("10.0"),
        heures_reelles=Decimal("12.0"), note_incident="",
    ))
    db.commit()

    csv_bytes = (
        "# DONNÉES FICTIVES\n"
        "JournalCode;EcritureDate;CompteNum;CompteLib;PieceRef;EcritureLib;Debit;Credit\n"
        "VE;20261022;706000;Prestations;F2026-001;Fact M. Le Goff;;7525,08\n"
        "BQ;20261125;512000;Banque;REL5;VIR CLIENT;5000,00;\n"
        "AC;20260628;607000;Achats;FA7499;FENETRALU;3000,00;\n"
    ).encode("latin-1")

    imp = client.post(
        "/api/comptabilite/import-csv",
        files={"file": ("export_compta_test.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200
    res = imp.json()
    assert res["import"]["lignes_importees"] == 3
    assert res["import"]["total_facture_ht"] == 7525.08
    assert res["import"]["total_encaisse_ht"] == 5000.0
    assert res["import"]["total_achats_ht"] == 3000.0

    synth = client.get("/api/comptabilite/synthese").json()
    assert synth["tva_collectee"] == round(7525.08 * 0.10, 2)
    assert synth["tva_deductible"] == round(3000.0 * 0.20, 2)
    assert synth["solde_tva"] == round(synth["tva_collectee"] - synth["tva_deductible"], 2)
    assert len(synth["marges_chantiers"]) == 1
    marge = synth["marges_chantiers"][0]
    assert marge["client"] == "M. Le Goff"
    assert marge["heures_reelles"] == 12.0
    assert marge["cout_mo_reelle"] == 660.0  # 12h * 55 €/h


def test_api_scanner_facture_fournisseur_et_alias(client):
    r = client.post(
        "/api/factures-fournisseurs/scanner",
        params={"utiliser_llm": False},
        files={"file": ("scan_DOC_20260156.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert r.status_code == 201
    f = r.json()
    assert f["numero_facture"] == "FA4288"
    assert f["fournisseur_nom"] == "KPRO Menuiseries"
    assert f["calcul_juste"] is True
    refs_canon = {l["ref_fournisseur_brute"]: l["produit_ref_canonique"] for l in f["lignes"]}
    assert refs_canon["FENPVC2V"] == "PVC-FEN-CONF-04"
    assert refs_canon["PF PVC"] == "PVC-PORTE-FEN-05"
    assert refs_canon["FEN-BOIS-2V"] == "BOIS-FEN-CHENE-06"

    liste = client.get("/api/factures-fournisseurs")
    assert liste.status_code == 200
    assert any(x["numero_facture"] == "FA4288" for x in liste.json())


def test_neo4j_ontologie_v3_alias_et_fournisseurs_externes():
    assert VERSION == 3
    assert resoudre_alias_produit("FENPVC2V") == "PVC-FEN-CONF-04"
    assert resoudre_alias_produit("BAIE ALU 240") == "KL-BAIE-ALU-02"
    assert resoudre_alias_produit("VR ELEC SOMFY") == "VR-ELEC-SOMFY-09"
    assert resoudre_alias_produit("PE ALU") == "KL-PORTE-ALU-03"
    assert set(FOURNISSEURS_EXTERNES) == {"KPRO Menuiseries", "Menuiz'Ouest", "FenêtrAlu SAS"}

    ref = lire_referentiel()
    assert len(ref.alias) == len(ALIAS_PRODUITS)
    assert any(a["code"] == "FENPVC2V" and a["produit_ref"] == "PVC-FEN-CONF-04" for a in ref.alias)
    assert len(ref.fournisseurs_externes) == 3
    # Rétrocompatibilité stricte : ref.fournisseurs reste les 6 fournisseurs du classeur Excel
    assert len(ref.fournisseurs) == 6
