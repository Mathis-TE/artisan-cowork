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
    """Vrai dès qu'un mot de passe est configuré : en local sans mot de passe, l'application reste ouverte."""
    return bool(os.getenv("AUTH_MOT_DE_PASSE", "").strip())


def utilisateur_attendu() -> str:
    """Identifiant attendu à la connexion (AUTH_UTILISATEUR, « bruno » par défaut)."""
    return os.getenv("AUTH_UTILISATEUR", "").strip() or "bruno"


def cookie_securise() -> bool:
    """Faux seulement si AUTH_COOKIE_SECURE=0 : les tests et le local tournent en HTTP."""
    return os.getenv("AUTH_COOKIE_SECURE", "1").strip() != "0"


def verifier_configuration() -> None:
    """Au démarrage : un mot de passe sans secret laisserait signer des cookies avec une clé vide."""
    if protection_active() and not os.getenv("AUTH_SECRET", "").strip():
        raise RuntimeError("AUTH_MOT_DE_PASSE est défini sans AUTH_SECRET : définissez une clé secrète longue.")


def _signature(charge: str) -> str:
    cle = os.getenv("AUTH_SECRET", "").encode()
    return hmac.new(cle, charge.encode(), hashlib.sha256).hexdigest()


def creer_jeton(utilisateur: str, maintenant: float | None = None) -> str:
    """Jeton de session `charge.signature` : la charge (utilisateur, expiration) en base64, signée en HMAC-SHA256
    avec AUTH_SECRET.
    """
    expire = int((maintenant if maintenant is not None else time.time()) + DUREE_SESSION_S)
    charge = base64.urlsafe_b64encode(json.dumps({"u": utilisateur, "exp": expire}).encode()).decode().rstrip("=")
    return f"{charge}.{_signature(charge)}"


def lire_jeton(jeton: str | None, maintenant: float | None = None) -> str | None:
    """L'utilisateur d'un jeton valide (bonne signature, pas expiré), sinon None."""
    # un cookie forgé peut contenir n'importe quel caractère : compare_digest refuserait le non-ASCII (erreur 500)
    if not jeton or not jeton.isascii() or jeton.count(".") != 1:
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
    fin de la fenêtre. En secours, `max_global` échecs toutes adresses confondues bloquent tout le monde : si une adresse
    était malgré tout falsifiable, l'attaque reste lente. En mémoire : l'API tourne dans un seul processus."""

    def __init__(self, max_echecs: int = 5, fenetre_s: int = 900, max_global: int = 50):
        self.max_echecs, self.fenetre_s, self.max_global = max_echecs, fenetre_s, max_global
        self._echecs: dict[str, list[float]] = {}
        self._verrou = threading.Lock()

    def _purger(self, maintenant: float) -> None:
        """Oublie les échecs sortis de la fenêtre : la mémoire ne grandit pas avec des adresses de passage."""
        for ip in list(self._echecs):
            recents = [t for t in self._echecs[ip] if maintenant - t < self.fenetre_s]
            if recents:
                self._echecs[ip] = recents
            else:
                del self._echecs[ip]

    def bloque(self, ip: str) -> bool:
        """Vrai si cette adresse a trop d'échecs récents, ou si le plafond global est atteint."""
        with self._verrou:
            self._purger(time.time())
            total = sum(len(t) for t in self._echecs.values())
            return len(self._echecs.get(ip, [])) >= self.max_echecs or total >= self.max_global

    def echec(self, ip: str) -> None:
        """Note un mot de passe faux pour cette adresse."""
        with self._verrou:
            maintenant = time.time()
            self._purger(maintenant)
            self._echecs.setdefault(ip, []).append(maintenant)

    def reussite(self, ip: str) -> None:
        """Une connexion réussie efface les échecs de l'adresse."""
        with self._verrou:
            self._echecs.pop(ip, None)

    def vider(self) -> None:
        """Remet le compteur à zéro (utilisé par les tests)."""
        with self._verrou:
            self._echecs.clear()
