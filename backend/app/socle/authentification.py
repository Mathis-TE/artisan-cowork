"""Connexion de Bruno, seul compte de l'application : protège la version en ligne.

Le compte vit dans l'environnement, relu à chaque appel :
- AUTH_UTILISATEUR    identifiant (bruno par défaut)
- AUTH_MOT_DE_PASSE   absent ou vide : protection coupée (docker compose local, tests, démo locale)
- AUTH_SECRET         clé qui signe le cookie ; obligatoire dès qu'un mot de passe est défini
- AUTH_COOKIE_SECURE  1 par défaut : cookie envoyé en HTTPS seulement (0 pour les tests en HTTP)

La session est un cookie `session` HttpOnly : utilisateur et expiration, signés HMAC-SHA256. Rien n'est gardé côté
serveur : une déconnexion efface le cookie du navigateur, mais une copie volée resterait valable jusqu'à expiration.
"""
import base64
import hashlib
import hmac
import json
import os
import threading
import time

NOM_COOKIE = "session"
DUREE_SESSION_S = 12 * 3600


def protection_active() -> bool:
    return bool(os.getenv("AUTH_MOT_DE_PASSE", "").strip())


def utilisateur_attendu() -> str:
    return os.getenv("AUTH_UTILISATEUR", "").strip() or "bruno"


def cookie_securise() -> bool:
    return os.getenv("AUTH_COOKIE_SECURE", "1").strip() != "0"


def verifier_configuration() -> None:
    """Au démarrage : un mot de passe sans secret laisserait signer des cookies avec une clé vide."""
    if protection_active() and not os.getenv("AUTH_SECRET", "").strip():
        raise RuntimeError("AUTH_MOT_DE_PASSE est défini sans AUTH_SECRET : définissez une clé secrète longue.")


def _signature(charge: str) -> str:
    cle = os.getenv("AUTH_SECRET", "").encode()
    return hmac.new(cle, charge.encode(), hashlib.sha256).hexdigest()


def creer_jeton(utilisateur: str, maintenant: float | None = None) -> str:
    expire = int((maintenant if maintenant is not None else time.time()) + DUREE_SESSION_S)
    charge = base64.urlsafe_b64encode(json.dumps({"u": utilisateur, "exp": expire}).encode()).decode().rstrip("=")
    return f"{charge}.{_signature(charge)}"


def lire_jeton(jeton: str | None, maintenant: float | None = None) -> str | None:
    """L'utilisateur d'un jeton valide (bonne signature, pas expiré), sinon None."""
    if not jeton or jeton.count(".") != 1:
        return None
    charge, signature = jeton.split(".")
    if not hmac.compare_digest(signature, _signature(charge)):
        return None
    try:
        donnees = json.loads(base64.urlsafe_b64decode(charge + "=" * (-len(charge) % 4)))
        utilisateur, expire = str(donnees["u"]), float(donnees["exp"])
    except (ValueError, KeyError, TypeError):
        return None
    if expire <= (maintenant if maintenant is not None else time.time()):
        return None
    return utilisateur


def identifiants_valides(utilisateur: str, mot_de_passe: str) -> bool:
    """Comparaisons à temps constant, toutes deux faites : la durée ne dit pas lequel est faux."""
    bon_utilisateur = hmac.compare_digest(utilisateur.strip().lower().encode(), utilisateur_attendu().lower().encode())
    bon_mot_de_passe = hmac.compare_digest(mot_de_passe.encode(), os.getenv("AUTH_MOT_DE_PASSE", "").strip().encode())
    return protection_active() and bon_utilisateur and bon_mot_de_passe


class LimiteurTentatives:
    """Contre la force brute : après `max_echecs` échecs en `fenetre_s` secondes, une adresse est bloquée jusqu'à la
    fin de la fenêtre. En mémoire : l'API tourne dans un seul processus."""

    def __init__(self, max_echecs: int = 5, fenetre_s: int = 900):
        self.max_echecs, self.fenetre_s = max_echecs, fenetre_s
        self._echecs: dict[str, list[float]] = {}
        self._verrou = threading.Lock()

    def _recents(self, ip: str, maintenant: float) -> list[float]:
        recents = [t for t in self._echecs.get(ip, []) if maintenant - t < self.fenetre_s]
        self._echecs[ip] = recents
        return recents

    def bloque(self, ip: str) -> bool:
        with self._verrou:
            return len(self._recents(ip, time.time())) >= self.max_echecs

    def echec(self, ip: str) -> None:
        with self._verrou:
            self._recents(ip, time.time()).append(time.time())

    def reussite(self, ip: str) -> None:
        with self._verrou:
            self._echecs.pop(ip, None)

    def vider(self) -> None:
        with self._verrou:
            self._echecs.clear()
