"""Tests d'acceptation des tâches encore à faire (colonne « À faire » du tableau GitHub Projects).

Chaque test porte le numéro de son issue. Il est marqué xfail : la CI reste verte tant que la tâche
n'est pas livrée, et le rapport pytest affiche « XPASS » dès qu'elle l'est. Quand c'est le cas,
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


@a_faire(23, "POST /api/notes/extraire")
def test_extraire_note_de_chantier(client):
    r = client.post("/api/notes/extraire", json={"texte": "Mme Gaudin, maison de 1985 à Angers : remplacer la baie du salon."})
    assert r.status_code == 200
    assert {"client", "ouvrages"} <= r.json().keys()


@a_faire(24, "notes de chantier en base")
def test_notes_de_chantier_en_base(client):
    r = client.get("/api/notes")
    assert r.status_code == 200 and len(r.json()) == 4


@a_faire(25, "GET /api/dashboard")
def test_dashboard_kpi(client):
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    assert {"pipeline", "taux_signature"} <= r.json().keys()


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


@a_faire(34, "compta par mois")
def test_compta_par_mois(client):
    r = client.get("/api/compta")
    assert r.status_code == 200 and r.json()
