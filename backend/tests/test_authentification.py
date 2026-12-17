"""Connexion de Bruno : cookie de session signé, API protégée dès qu'un mot de passe est configuré."""
import time

import pytest

from app.main import app
from app.socle.authentification import creer_jeton, lire_jeton, verifier_configuration

BRUNO = {"utilisateur": "bruno", "mot_de_passe": "secret-test"}


@pytest.fixture()
def protege(monkeypatch):
    monkeypatch.setenv("AUTH_MOT_DE_PASSE", "secret-test")
    monkeypatch.setenv("AUTH_SECRET", "cle-test")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "0")
    monkeypatch.delenv("AUTH_UTILISATEUR", raising=False)
    app.state.limiteur.vider()
    yield
    app.state.limiteur.vider()


def test_sans_mot_de_passe_protection_coupee(client, monkeypatch):
    monkeypatch.delenv("AUTH_MOT_DE_PASSE", raising=False)
    assert client.get("/api/produits").status_code == 200
    assert client.get("/api/auth/session").json() == {"connecte": True, "utilisateur": None, "protection": False}


def test_route_protegee_sans_session(client, protege):
    for chemin in ("/api/produits", "/api/inexistante"):
        r = client.get(chemin)
        assert r.status_code == 401 and r.json() == {"detail": "Connexion requise."}
    assert client.post("/api/copilote/question", json={"question": "hello"}).status_code == 401
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/auth/session").json() == {"connecte": False, "utilisateur": None, "protection": True}


def test_connexion_puis_acces_puis_deconnexion(client, protege):
    r = client.post("/api/auth/connexion", json=BRUNO)
    assert r.status_code == 204
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("session=") and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    assert "Max-Age=43200" in cookie
    assert client.get("/api/produits").status_code == 200
    assert client.get("/api/auth/session").json() == {"connecte": True, "utilisateur": "bruno", "protection": True}
    assert client.post("/api/auth/deconnexion").status_code == 204
    assert client.get("/api/produits").status_code == 401


def test_cookie_secure_par_defaut(client, protege, monkeypatch):
    monkeypatch.delenv("AUTH_COOKIE_SECURE")
    r = client.post("/api/auth/connexion", json=BRUNO)
    assert "Secure" in r.headers["set-cookie"]


def test_identifiants_faux(client, protege):
    a = client.post("/api/auth/connexion", json={**BRUNO, "mot_de_passe": "faux"})
    b = client.post("/api/auth/connexion", json={**BRUNO, "utilisateur": "autre"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "Identifiant ou mot de passe incorrect."}
    assert "set-cookie" not in a.headers


def test_cookie_falsifie_ou_expire_refuse(client, protege):
    bon = creer_jeton("bruno")
    assert lire_jeton(bon) == "bruno"
    falsifie = bon[:-1] + ("0" if bon[-1] != "0" else "1")
    expire = creer_jeton("bruno", maintenant=time.time() - 13 * 3600)
    for jeton in (falsifie, "", "abc", "a.b.c", expire, None):
        assert lire_jeton(jeton) is None
    for jeton in (falsifie, "abc", expire):
        client.cookies.set("session", jeton)
        assert client.get("/api/produits").status_code == 401


def test_jeton_signe_avec_un_autre_secret_refuse(protege, monkeypatch):
    jeton = creer_jeton("bruno")
    monkeypatch.setenv("AUTH_SECRET", "autre-cle")
    assert lire_jeton(jeton) is None


def test_trop_de_tentatives_bloque(client, protege):
    for _ in range(5):
        assert client.post("/api/auth/connexion", json={**BRUNO, "mot_de_passe": "faux"}).status_code == 401
    r = client.post("/api/auth/connexion", json=BRUNO)
    assert r.status_code == 429
    assert r.json() == {"detail": "Trop de tentatives : réessayez dans quelques minutes."}


def test_mot_de_passe_sans_secret_refuse_de_demarrer(monkeypatch):
    monkeypatch.setenv("AUTH_MOT_DE_PASSE", "secret-test")
    monkeypatch.delenv("AUTH_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        verifier_configuration()
    monkeypatch.delenv("AUTH_MOT_DE_PASSE")
    verifier_configuration()  # protection coupée : rien à vérifier
