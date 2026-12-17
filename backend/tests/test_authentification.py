"""Connexion de Bruno : cookie de session signé, API protégée dès qu'un mot de passe est configuré."""
import time

import pytest

from app.main import app
from app.domaines.auth.routes import adresse_client
from app.socle.authentification import LimiteurTentatives, creer_jeton, lire_jeton, verifier_configuration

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
    for jeton in (falsifie, "", "abc", "a.b.c", expire, None, "a.\xe9", "\xe9.abc"):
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


def test_cookie_non_ascii_refuse_sans_erreur_500(client, protege):
    r = client.get("/api/produits", headers={"Cookie": "session=a.\xe9".encode("latin-1")})
    assert r.status_code == 401


class _Requete:
    def __init__(self, xff=None, hote="172.18.0.5"):
        self.headers = {"x-forwarded-for": xff} if xff is not None else {}
        self.client = type("C", (), {"host": hote})()


def test_adresse_client_ignore_ce_que_le_client_ajoute():
    """Derrière Railway puis nginx : « ce que le client a écrit…, IP réelle (ajoutée par Railway), IP de Railway (ajoutée
    par nginx) ». L'avant-dernière est la seule fiable ; en local (nginx seul), il n'y en a qu'une."""
    assert adresse_client(_Requete("10.0.0.1, 203.0.113.5, 100.64.0.2")) == "203.0.113.5"
    assert adresse_client(_Requete("203.0.113.5, 100.64.0.2")) == "203.0.113.5"
    assert adresse_client(_Requete("172.18.0.1")) == "172.18.0.1"
    assert adresse_client(_Requete()) == "172.18.0.5"


def test_fausses_adresses_ne_contournent_pas_le_blocage(client, protege):
    for i in range(5):
        r = client.post("/api/auth/connexion", json={**BRUNO, "mot_de_passe": "faux"},
                        headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.5, 100.64.0.2"})
        assert r.status_code == 401
    r = client.post("/api/auth/connexion", json=BRUNO, headers={"X-Forwarded-For": "10.9.9.9, 203.0.113.5, 100.64.0.2"})
    assert r.status_code == 429


def test_plafond_global_d_echecs():
    """En secours, si l'adresse réelle était quand même falsifiable : 50 échecs toutes adresses confondues bloquent."""
    limiteur = LimiteurTentatives(max_echecs=5, max_global=50)
    for i in range(50):
        limiteur.echec(f"10.0.{i // 250}.{i % 250}")
    assert limiteur.bloque("198.51.100.7")
