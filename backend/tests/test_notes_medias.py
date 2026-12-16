"""Notes par photo (OCR) et par la voix (transcription) : le texte est proposé à Bruno, jamais enregistré d'office."""
import pytest

from app import routes_affaires
from app.services import ServiceIndisponible


@pytest.fixture()
def affaire(client, tmp_path, monkeypatch):
    monkeypatch.setattr(routes_affaires, "dossier_uploads", lambda: tmp_path)
    return client.post("/api/affaires", json={"client_nom": "Gaudin", "titre": "Baie"}).json()


def _photo(client, affaire, nom="note.jpg", mime="image/jpeg", contenu=b"\xff\xd8image"):
    return client.post(f"/api/affaires/{affaire['id']}/notes/photo", files={"fichier": (nom, contenu, mime)})


def test_photo_renvoie_le_texte_sans_creer_de_note(client, affaire, monkeypatch, tmp_path):
    vus = []
    monkeypatch.setattr(routes_affaires, "lire_image", lambda c, m: vus.append((c, m)) or "baie 240 alu")
    r = _photo(client, affaire)
    assert r.status_code == 200, r.text
    assert r.json()["texte"] == "baie 240 alu"
    assert vus == [(b"\xff\xd8image", "image/jpeg")]
    assert (tmp_path / r.json()["fichier"]).read_bytes() == b"\xff\xd8image"  # original conservé
    assert client.get(f"/api/affaires/{affaire['id']}").json()["notes"] == []


def test_photo_sans_cle_503_message_fr(client, affaire, monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r = _photo(client, affaire)
    assert r.status_code == 503
    assert r.json()["detail"] == "OCR non configuré : ajoutez MISTRAL_API_KEY ou GROQ_API_KEY."


def test_ocr_mistral_indisponible_bascule_sur_groq(monkeypatch):
    from app.services import ocr

    monkeypatch.setenv("MISTRAL_API_KEY", "x")
    monkeypatch.setenv("GROQ_API_KEY", "y")

    def mistral_402(contenu, mime, cle):
        raise RuntimeError("402 You need a subscription")

    monkeypatch.setattr(ocr, "_mistral", mistral_402)
    monkeypatch.setattr(ocr, "_groq", lambda contenu, mime, cle: "<think>je lis</think>\nbaie 240 alu")
    assert ocr.lire_image(b"img", "image/jpeg") == "baie 240 alu"


def test_ocr_sans_mistral_utilise_groq(monkeypatch):
    from app.services import ocr

    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "y")
    monkeypatch.setattr(ocr, "_groq", lambda contenu, mime, cle: "4 fen pvc 2v")
    assert ocr.lire_image(b"img", "image/png") == "4 fen pvc 2v"


def test_erreur_du_fournisseur_502(client, affaire, monkeypatch):
    def en_panne(contenu, mime):
        raise RuntimeError("réponse 500 du fournisseur")

    monkeypatch.setattr(routes_affaires, "lire_image", en_panne)
    r = _photo(client, affaire)
    assert r.status_code == 502 and r.json()["detail"] == "Le service a renvoyé une erreur."


def test_format_refuse_415(client, affaire):
    assert _photo(client, affaire, nom="note.pdf", mime="application/pdf").status_code == 415
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal", files={"fichier": ("a.txt", b"x", "text/plain")})
    assert r.status_code == 415


def test_photo_trop_lourde_413(client, affaire):
    assert _photo(client, affaire, contenu=b"x" * (10 * 1024 * 1024 + 1)).status_code == 413


def test_vocal_renvoie_la_transcription(client, affaire, monkeypatch):
    monkeypatch.setattr(routes_affaires, "transcrire", lambda c, n: "la porte d'entrée en alu gris")
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal",
                    files={"fichier": ("memo.webm", b"OggS", "audio/webm;codecs=opus")})
    assert r.status_code == 200 and r.json()["texte"] == "la porte d'entrée en alu gris"


def test_vocal_sans_cle_503(client, affaire, monkeypatch):
    def sans_cle(contenu, nom):
        raise ServiceIndisponible("Transcription non configurée : ajoutez GROQ_API_KEY.")

    monkeypatch.setattr(routes_affaires, "transcrire", sans_cle)
    r = client.post(f"/api/affaires/{affaire['id']}/notes/vocal", files={"fichier": ("m.webm", b"x", "audio/webm")})
    assert r.status_code == 503 and "GROQ_API_KEY" in r.json()["detail"]


def test_transcription_sans_cle(monkeypatch):
    from app.services.transcription import transcrire

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ServiceIndisponible, match="ajoutez GROQ_API_KEY"):
        transcrire(b"x", "m.webm")
