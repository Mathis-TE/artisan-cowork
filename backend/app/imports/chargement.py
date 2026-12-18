"""Chargement initial des données de Bruno, appelé une fois au démarrage de l'API (voir main.py)."""
import logging

from sqlalchemy.orm import Session

from .affaires import seed_affaires
from .metier import seed_metier
from .referentiel import chemin_referentiel, seed_referentiel

log = logging.getLogger(__name__)


class ChargementInitial:
    """Au démarrage : référentiel Excel, affaires des notes de chantier, puis compta, planning et ancien suivi
    des devis. Chaque étape ne fait rien si ses données sont déjà en base."""

    def __init__(self, db: Session):
        self.db = db

    def executer(self) -> None:
        """Lance les imports dans l'ordre. L'absence des fichiers métier n'empêche pas le démarrage."""
        seed_referentiel(self.db)
        seed_affaires(self.db)
        try:
            seed_metier(self.db, chemin_referentiel().parent)
        except FileNotFoundError as e:
            log.info("Données métier absentes, rien à importer : %s", e)
