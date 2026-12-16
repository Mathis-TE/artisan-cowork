"""Devis vocal avec un faux Whisper et un faux LLM : ni Groq ni Ollama."""
import pytest

from app.main import app
from app.routes_vocal import get_chat_devis, get_transcripteur
from app.vocal.extraction import DevisExtrait, LigneExtraite
from app.vocal.stt import Transcription

MEMO = ("visite Gaudin à Angers, maison de 1978. Dans le salon une baie alu 240 anthracite, et puis trois volets "
        "roulants électriques Somfy. Attention l'accès au jardin est étroit, il faudra être deux.")


class FauxChat:
    """Imite chat.with_structured_output(DevisExtrait).invoke(messages)."""
    model_name = "faux-llm"

    def __init__(self, extrait: DevisExtrait | None):
        self.extrait, self.messages, self.schema = extrait, None, None

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        self.messages = messages
        return self.extrait


def _extrait(**kw) -> DevisExtrait:
    base = dict(
        client="M. Gaudin", ville="Angers", objet="Baie alu et 3 volets roulants",
        lignes=[LigneExtraite(ref_produit="KL-BAIE-ALU-02", quantite=1, entendu="une baie alu 240 anthracite"),
                LigneExtraite(ref_produit="VR-ELEC-SOMFY-09", quantite=3, entendu="trois volets roulants électriques")],
        majorations_chantier=["MAJ-CHNT-ACCES-08"], logement_plus_2ans=True, local_pro=False, zones_ombre=[],
    )
    return DevisExtrait(**(base | kw))


@pytest.fixture()
def vocal(client):
    etat = {"chat": FauxChat(_extrait()), "audio": []}

    def transcripteur(audio: bytes, nom: str) -> Transcription:
        etat["audio"].append((audio, nom))
        return Transcription(texte=MEMO, modele="faux-whisper")

    app.dependency_overrides[get_transcripteur] = lambda: transcripteur
    app.dependency_overrides[get_chat_devis] = lambda: etat["chat"]
    yield client, etat
    app.dependency_overrides.pop(get_transcripteur, None)
    app.dependency_overrides.pop(get_chat_devis, None)


AUDIO = {"audio": ("memo.webm", b"\x1aE\xdf\xa3 faux audio", "audio/webm")}


def test_audio_vers_devis_cree_un_brouillon_chiffre_par_le_moteur(vocal):
    client, etat = vocal
    r = client.post("/api/vocal/audio-vers-devis", files=AUDIO)
    assert r.status_code == 201, r.text
    corps = r.json()
    assert etat["audio"] == [(b"\x1aE\xdf\xa3 faux audio", "memo.webm")]
    assert corps["transcription"] == MEMO
    assert (corps["modele_stt"], corps["modele_llm"]) == ("faux-whisper", "faux-llm")
    assert [(l["ref_produit"], l["quantite"]) for l in corps["lignes"]] == [("KL-BAIE-ALU-02", 1), ("VR-ELEC-SOMFY-09", 3)]

    devis = corps["devis"]
    assert devis["statut"] == "brouillon" and devis["valide_par_bruno"] is False
    assert (devis["client"], devis["ville"]) == ("M. Gaudin", "Angers")
    # le prix vient du moteur : même total qu'un chiffrage à blanc des mêmes lignes
    attendu = client.post("/api/pre-devis/calculer", json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}, {"ref_produit": "VR-ELEC-SOMFY-09", "quantite": 3}],
        "majorations_chantier": ["MAJ-CHNT-ACCES-08"], "logement_plus_2ans": True,
    }).json()
    assert devis["total_ttc"] == attendu["total_ttc"]
    detail = client.get(f"/api/devis/{devis['numero']}").json()
    assert all(l["majorations"] == ["MAJ-CHNT-ACCES-08"] for l in detail["lignes"])


def test_le_llm_recoit_le_catalogue_et_la_transcription(vocal):
    client, etat = vocal
    client.post("/api/vocal/devis", json={"transcription": MEMO})
    systeme, humain = etat["chat"].messages
    assert etat["chat"].schema is DevisExtrait
    assert "KL-BAIE-ALU-02" in systeme.content and "MAJ-CHNT-DEPOSE-07" in systeme.content
    assert "Ne calcule aucun prix" in systeme.content
    assert MEMO in humain.content


def test_garde_fou_ecarte_ce_qui_n_est_pas_au_catalogue(vocal):
    client, etat = vocal
    etat["chat"] = FauxChat(_extrait(
        client="", logement_plus_2ans=None, majorations_chantier=["MAJ-INVENTEE"], zones_ombre=["Couleur à confirmer"],
        lignes=[LigneExtraite(ref_produit="KL-BAIE-ALU-02", quantite=1, entendu="une baie alu"),
                LigneExtraite(ref_produit="PERGOLA-99", quantite=1, entendu="une pergola")],
    ))
    corps = client.post("/api/vocal/devis", json={"transcription": MEMO}).json()
    assert [l["ref_produit"] for l in corps["lignes"]] == ["KL-BAIE-ALU-02"]
    assert corps["majorations_chantier"] == []
    assert corps["logement_plus_2ans"] is True  # hypothèse par défaut, signalée
    zones = " | ".join(corps["zones_ombre"])
    for attendu in ("Couleur à confirmer", "PERGOLA-99", "MAJ-INVENTEE", "Âge du logement", "Nom du client"):
        assert attendu in zones
    assert corps["devis"]["client"] == "Client à préciser"


def test_aucun_produit_reconnu_pas_de_devis(vocal):
    client, etat = vocal
    etat["chat"] = FauxChat(_extrait(lignes=[]))
    corps = client.post("/api/vocal/devis", json={"transcription": "bonjour, je rappellerai"}).json()
    assert corps["devis"] is None
    assert any("pas de devis créé" in z for z in corps["zones_ombre"])
    assert client.get("/api/devis").json() == []


def test_llm_sans_reponse_structuree(vocal):
    client, etat = vocal
    etat["chat"] = FauxChat(None)
    assert client.post("/api/vocal/devis", json={"transcription": MEMO}).status_code == 502


def test_transcription_seule(vocal):
    client, _ = vocal
    r = client.post("/api/vocal/transcrire", files=AUDIO)
    assert r.json() == {"transcription": MEMO, "modele_stt": "faux-whisper"}


def test_audio_refuse(vocal):
    client, _ = vocal
    assert client.post("/api/vocal/transcrire", files={"audio": ("memo.txt", b"x", "text/plain")}).status_code == 415
    assert client.post("/api/vocal/transcrire", files={"audio": ("memo.mp3", b"", "audio/mpeg")}).status_code == 422


def test_stt_non_configure(client, monkeypatch):
    monkeypatch.setenv("STT_FOURNISSEUR", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r = client.post("/api/vocal/transcrire", files=AUDIO)
    assert r.status_code == 503 and "GROQ_API_KEY" in r.json()["detail"]


def test_incoherence_entre_ce_qui_est_dit_et_le_produit_retenu(vocal):
    """Cas réel (qwen3:8b sur note_04) : « volets battants en bois » devenus un volet roulant motorisé."""
    client, etat = vocal
    etat["chat"] = FauxChat(_extrait(lignes=[
        LigneExtraite(ref_produit="VR-ELEC-SOMFY-09", quantite=2, entendu="les volets battants en bois"),
        LigneExtraite(ref_produit="KL-PORTE-ALU-03", quantite=1, entendu="la porte d'entrée en alu gris"),
        LigneExtraite(ref_produit="PVC-FEN-CONF-04", quantite=1, entendu="une fenêtre bois"),
    ]))
    zones = client.post("/api/vocal/devis", json={"transcription": MEMO}).json()["zones_ombre"]
    assert any("VR-ELEC-SOMFY-09 à vérifier (volet battant demandé, volet roulant retenu)" in z for z in zones)
    assert any("PVC-FEN-CONF-04 à vérifier (matériau dit : bois ; produit : PVC)" in z for z in zones)
    assert not any("KL-PORTE-ALU-03" in z for z in zones)


def test_gemini_sans_cle(client, monkeypatch):
    from app.copilote.llm import LLMNonConfigure, creer_chat

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMNonConfigure, match="GEMINI_API_KEY"):
        creer_chat(nom_fournisseur="gemini")
    monkeypatch.setenv("STT_FOURNISSEUR", "gemini")
    r = client.post("/api/vocal/transcrire", files=AUDIO)
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]
