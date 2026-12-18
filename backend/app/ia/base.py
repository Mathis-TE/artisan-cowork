"""Outil commun aux fournisseurs d'IA : un appel externe qui échoue devient une erreur métier lisible (502)."""
import logging
from collections.abc import Callable
from typing import TypeVar

from ..socle.erreurs import ErreurMetier, ErreurServiceExterne

log = logging.getLogger(__name__)
R = TypeVar("R")


def proteger(appel: Callable[..., R], *args) -> R:
    """Appelle un service externe. Ses erreurs techniques (réseau, réponse du fournisseur) deviennent un message
    en français, sans trace Python côté navigateur ; les erreurs métier (clé absente…) passent telles quelles."""
    try:
        return appel(*args)
    except ErreurMetier:
        raise
    except Exception as e:
        log.warning("Service externe en erreur : %s", e)
        raise ErreurServiceExterne("Le service a renvoyé une erreur.") from e
