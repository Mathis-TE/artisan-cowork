"""Tests d'acceptation des tâches suivies dans le tableau GitHub Projects.

Les tests des tâches à faire sont marqués xfail : la CI reste verte tant que la tâche n'est pas
livrée, et le rapport pytest affiche « XPASS » dès qu'elle l'est. Quand c'est le cas,
retirer le marqueur pour que le test protège la fonction pour de bon (et ajuster le contrat si besoin).
"""
import pytest


def a_faire(issue: int, quoi: str):
    return pytest.mark.xfail(reason=f"À faire : issue #{issue} ({quoi})", strict=False)


@a_faire(22, "Mistral en secours")
def test_fournisseur_mistral_accepte(monkeypatch):
    from app.copilote import llm

    monkeypatch.setenv("LLM_FOURNISSEUR", "mistral")
    assert llm.fournisseur() == "mistral"


# Issue #23 : extraction NER via la route livrée, sans appel au LLM.
def test_extraire_note_de_chantier(client):
    r = client.post("/api/notes-chantier", json={
        "contenu_brut": "Mme Gaudin, maison de 1985 à Angers : remplacer la baie 240 alu du salon.",
        "utiliser_llm": False,
    })
    assert r.status_code == 201
    assert {"client", "ouvrages"} <= r.json()["entites"].keys()
    assert r.json()["pre_devis_propose"]["lignes"]


# Issue #24 : les notes importées sont accessibles depuis la liste.
def test_notes_de_chantier_en_base(client):
    creation = client.post("/api/notes-chantier/upload", params={"utiliser_llm": False},
                           files={"file": ("note_test.txt", "Maison de 1985 : baie alu 240.", "text/plain")})
    assert creation.status_code == 201
    note = creation.json()["note"]
    r = client.get("/api/notes-chantier")
    assert r.status_code == 200
    assert r.json()["compteurs"]["total"] == 1
    assert r.json()["notes"][0]["id"] == note["id"]
    assert r.json()["notes"][0]["fichier"] == "note_test.txt"


# Issue #25 : le tableau de bord gère aussi une base sans devis.
def test_dashboard_kpi(client):
    r = client.get("/api/crm/dashboard")
    assert r.status_code == 200
    assert r.json()["devis_total"] == 0
    assert r.json()["taux_signature"] == 0
    assert all(p["nombre"] == 0 for p in r.json()["pipeline"])


@a_faire(26, "alertes CRM")
def test_alerte_devis_sans_reponse(client):
    alertes = client.get("/api/alertes", params={"aujourdhui": "2026-12-16"}).json()
    assert any(a.get("module") == "Devis" and "réponse" in a["titre"] for a in alertes)


@a_faire(27, "marge historique 38 % et budget cible")
def test_pre_devis_marge_historique_et_budget(client):
    r = client.post("/api/pre-devis/calculer", json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}], "budget_cible_ttc": 1000})
    b = r.json()
    assert "pu_marge_historique_ht" in b["lignes"][0]
    assert any("budget" in a.lower() for a in b["alertes"])


@a_faire(28, "PDF du devis")
def test_pdf_devis(client):
    c = client.post("/api/devis", json={"client": "M. Test", "ville": "Angers", "objet": "Baie",
                    "pre_devis": {"lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]}}).json()
    r = client.get(f"/api/devis/{c['numero']}/pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")


@a_faire(33, "brief du matin")
def test_brief_du_matin(client):
    r = client.get("/api/brief")
    assert r.status_code == 200 and r.json()


# Issue #34 : les douze mois sont renvoyés même sans mouvement.
def test_compta_par_mois(client):
    r = client.get("/api/comptabilite/synthese")
    assert r.status_code == 200
    mois = r.json()["serie_mensuelle"]
    assert [m["mois_num"] for m in mois] == list(range(1, 13))
    assert all(m["facture"] == m["encaisse"] == m["achats"] == 0 for m in mois)
