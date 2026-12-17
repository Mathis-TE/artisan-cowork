from datetime import date

from ...schemas import AlerteOut
from .sources import SourceAlertes

ORDRE_SEVERITE = {"critique": 0, "moderee": 1, "info": 2}


class ServiceAlertes:
    def __init__(self, sources: list[SourceAlertes]):
        self.sources = sources

    def lister(self, jour: date) -> list[AlerteOut]:
        """Toutes les alertes du jour, les critiques d'abord."""
        alertes = [a for s in self.sources for a in s.alertes(jour)]
        return sorted(alertes, key=lambda a: ORDRE_SEVERITE[a.severite])
