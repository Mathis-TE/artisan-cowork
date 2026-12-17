"""Routes /api/graphe (Neo4j réel, ignorées sans NEO4J_TEST_URI) et /api/copilote (faux LLM)."""
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.main import app
from app.routes_copilote import get_chat, get_graphe, get_schema
from tests.test_copilote_agent import _appel, _chat

DEMO = "aujourdhui=2026-12-15"


@pytest.fixture()
def api(graphe):
    app.dependency_overrides[get_graphe] = lambda: graphe
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_tva_sourcee(api):
    r = api.get("/api/graphe/tva", params={"ref": "KL-BAIE-ALU-02", "contextes": "logement_plus_2_ans"})
    assert r.status_code == 200
    assert (r.json()["code"], r.json()["taux_tva"]) == ("RGE-BAIE-02", 5.5)
    assert r.json()["sources"][0].startswith("RGE-BAIE-02 · ")


def test_tva_sans_contexte_demande_au_lieu_de_deviner(api):
    r = api.get("/api/graphe/tva", params={"ref": "KL-BAIE-ALU-02"})
    assert r.status_code == 200 and r.json()["decision"] is None


def test_tva_sans_contexte_dit_quand_le_produit_n_est_jamais_eligible(api):
    """Cas réel : « le volet Bubendorff, je peux le passer à 5,5 % ? » sans parler du logement. Le taux reste
    indécidable, mais l'inéligibilité RGE vaut pour tout logement : l'outil le dit au lieu de laisser croire
    que le 5,5 % dépend du contexte."""
    r = api.get("/api/graphe/tva", params={"ref": "VR-SOLAIRE-BUB-08"}).json()
    assert r["decision"] is None
    assert [(e["regle"], e["eligible"]) for e in r["eligibilites"]] == [("RGE-VOLET-04", False)]
    assert "VR-SOLAIRE-BUB-08 n'est pas éligible à RGE-VOLET-04" in r["message"]
    assert "quel que soit le logement" in r["message"]
    assert any(s.startswith("RGE-VOLET-04 · ") for s in r["sources"])


def test_tva_sans_contexte_produit_eligible_reste_a_demander(api):
    r = api.get("/api/graphe/tva", params={"ref": "KL-BAIE-ALU-02"}).json()
    assert r["decision"] is None
    assert [(e["regle"], e["eligible"]) for e in r["eligibilites"]] == [("RGE-BAIE-02", True)]
    assert "KL-BAIE-ALU-02 est éligible à RGE-BAIE-02" in r["message"]
    assert "Demander à Bruno" in r["message"]


def test_erreurs_explicites(api):
    assert api.get("/api/graphe/produits/N-EXISTE-PAS").status_code == 404
    assert api.get("/api/graphe/tva", params={"ref": "KL-BAIE-ALU-02", "contextes": "chateau"}).status_code == 422
    assert api.get("/api/graphe/regles/XYZ").status_code == 404


def test_accords_et_majorations(api):
    accords = api.get(f"/api/graphe/accords?{DEMO}").json()["accords"]
    assert sum(a["en_vigueur"] for a in accords) == 4
    m = api.get("/api/graphe/majorations", params={"contraintes": ["depose_totale", "hyper_centre_abf"]}).json()
    assert [x["code"] for x in m["majorations"]] == ["MAJ-CHNT-CENTRE-09", "MAJ-CHNT-DEPOSE-07"]


def test_question_au_copilote_de_bout_en_bout(api):
    appel = _appel("regle_tva", {"ref": "VR-SOLAIRE-BUB-08", "contextes": ["logement_plus_2_ans"]})
    app.dependency_overrides[get_chat] = lambda: _chat(appel, AIMessage(content="10 %."))
    app.dependency_overrides[get_schema] = lambda: None
    r = api.post(f"/api/copilote/question?{DEMO}", json={"question": "TVA du volet solaire, maison de 1978 ?"})
    assert r.status_code == 200
    corps = r.json()
    assert corps["reponse"] == "10 %."
    assert corps["outils"][0]["resultat"]["code"] == "TVA-RENO-STD-05"
    assert any("CGI Art. 279-0 bis" in s for s in corps["sources"])
    assert corps["alertes"] == []


def test_copilote_non_configure(monkeypatch):
    from app.routes_copilote import _chat as cache_chat

    monkeypatch.setenv("LLM_FOURNISSEUR", "huggingface")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGINGFACEHUB_API_TOKEN", raising=False)
    cache_chat.cache_clear()
    app.dependency_overrides[get_graphe] = lambda: None
    try:
        r = TestClient(app).post("/api/copilote/question", json={"question": "?"})
    finally:
        app.dependency_overrides.clear()
        cache_chat.cache_clear()
    assert r.status_code == 503 and "HF_TOKEN" in r.json()["detail"]


def test_question_vide_refusee():
    app.dependency_overrides[get_graphe] = lambda: None
    app.dependency_overrides[get_chat] = lambda: None
    app.dependency_overrides[get_schema] = lambda: None
    try:
        assert TestClient(app).post("/api/copilote/question", json={"question": ""}).status_code == 422
    finally:
        app.dependency_overrides.clear()
