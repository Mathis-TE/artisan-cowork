"""Accès à la base pour les écritures comptables."""
from sqlalchemy import select

from ...models import MouvementComptable
from ...socle.depot import Depot


class DepotMouvements(Depot[MouvementComptable]):
    modele = MouvementComptable
    libelle = "Écriture"

    def tous(self) -> list[MouvementComptable]:
        """Toutes les écritures."""
        return list(self.db.scalars(select(MouvementComptable)))

    def du_journal(self, journal: str) -> list[MouvementComptable]:
        """Écritures d'un journal (VE, BQ, AC, OD)."""
        return list(self.db.scalars(select(MouvementComptable).where(MouvementComptable.journal == journal)))
