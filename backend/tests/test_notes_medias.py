"""Notes par photo (OCR) et par la voix (transcription) : le texte est proposé à Bruno, jamais enregistré d'office."""
import pytest

from app.dependances import get_lecteur_image, get_transcripteur
from app.ia.ocr import LecteurAvecRepli, OcrMistral, VisionGroq, lecteur_depuis_env
from app.ia.transcription import TranscriptionNonConfiguree, WhisperGroq, transcripteur_depuis_env
from app.main import app
from app.socle.erreurs import ServiceIndisponible
from tests.faux import LecteurFixe, TranscripteurFixe


@pytest.fixture()
def affaire(client, stockage):
    return client.post("/api/affaires", json={"client_nom": "Gaudin", "titre": "Baie"}).json()


def _photo(client, affaire, nom="note.jpg", mime="image/jpeg", contenu=b"\xff\xd8image"):
    return client.post(f"/api/affaires/{affaire['id']}/notes/photo", files={"fichier": (nom, contenu, mime)})


def test_photo_renvoie_le_texte_sans_creer_de_note(client, affaire, stockage):
    lecteur = LecteurFixe("baie 240 alu")
    app.dependency_overrides[get_lecteur_image] = lambda: lecteur
    r = _photo(client, affaire)
    assert r.status_code == 200, r.text
    assert r.json()["texte"] == "baie 240 alu"
    assert lecteur.vus == [(b"\xff\xd8image", "image/jpeg")]
    assert (stockage / r.json()["fichier"]).read_bytes() == b"\xff\xd8image"  # original conservé
    assert client.get(f"/api/affaires/{affaire['id']}").json()["notes"] == []


def test_photo_sans_cle_503_message_fr(client, affaire, monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r = _photo(client, affaire)
    assert r.status_code == 503
    assert r.json()["detail"] == "OCR non configuré : ajoutez MISTRAL_API_KEY ou GROQ_API_KEY."


def test_ocr_mistral_indisponible_bascule_sur_groq():
    lecteur = LecteurAvecRepli(LecteurFixe(erreur=RuntimeError("402 You need a subscription")),
                               LecteurFixe("<think>je lis</think>\nbaie 240 alu"))
    assert lecteur.lire(b"img", "image/jpeg") == "baie 240 alu"


def test_le_lecteur_suit_les_cles_configurees(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "x")
    monkeypatch.setenv("GROQ_API_KEY", "y")
    lecteur = lecteur_depuis_env()
    assert isinstance(lecteur, LecteurAvecRepli)
    assert isinstance(lecteur.principal, OcrMistral) and isinstance(lecteur.secours, VisionGroq)
    monkeypatch.delenv("MISTRAL_API_KEY")
    assert isinstance(lecteur_depuis_env(), VisionGroq)


def test_erreur_du_fournisseur_502(client, affaire):
    app.dependency_overrides[get_lecteur_image] = lambda: LecteurFixe(erreur=RuntimeError("réponse 500 du fournisseur"))
    r = _photo(client, affaire)
    assert r.status_code == 502 and r.json()["detail"] == "Le service a renvoyé une erreur."


def test_format_refuse_415(client, affaire):
    assert _photo(client, affaire, nom="note.pdf", mime="application/pdf").status_code == 415
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal", files={"fichier": ("a.txt", b"x", "text/plain")})
    assert r.status_code == 415


def test_photo_trop_lourde_413(client, affaire):
    assert _photo(client, affaire, contenu=b"x" * (10 * 1024 * 1024 + 1)).status_code == 413


def test_vocal_renvoie_la_transcription(client, affaire):
    app.dependency_overrides[get_transcripteur] = lambda: TranscripteurFixe("la porte d'entrée en alu gris")
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal",
                    files={"fichier": ("memo.webm", b"OggS", "audio/webm;codecs=opus")})
    assert r.status_code == 200 and r.json()["texte"] == "la porte d'entrée en alu gris"


def test_vocal_sans_cle_503(client, affaire):
    app.dependency_overrides[get_transcripteur] = lambda: TranscriptionNonConfiguree()
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal", files={"fichier": ("m.webm", b"x", "audio/webm")})
    assert r.status_code == 503 and "GROQ_API_KEY" in r.json()["detail"]


def test_transcription_sans_cle(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ServiceIndisponible, match="ajoutez GROQ_API_KEY"):
        transcripteur_depuis_env().transcrire(b"x", "m.webm")
    monkeypatch.setenv("GROQ_API_KEY", "y")
    assert isinstance(transcripteur_depuis_env(), WhisperGroq)
