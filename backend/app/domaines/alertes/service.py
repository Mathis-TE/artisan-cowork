"""Assemble les alertes de toutes les sources et les trie par sévérité."""
from datetime import date

from ...schemas import AlerteOut
from .sources import SourceAlertes

ORDRE_SEVERITE = {"critique": 0, "moderee": 1, "info": 2}


class ServiceAlertes:
    """Interroge chaque source d'alertes (voir sources.py). Le tri est stable : à sévérité égale, l'ordre des
    sources est conservé.
    """
    def __init__(self, sources: list[SourceAlertes]):
        self.sources = sources

    def lister(self, jour: date) -> list[AlerteOut]:
        """Toutes les alertes du jour, les critiques d'abord."""
        alertes = [a for s in self.sources for a in s.alertes(jour)]
        return sorted(alertes, key=lambda a: ORDRE_SEVERITE[a.severite])
