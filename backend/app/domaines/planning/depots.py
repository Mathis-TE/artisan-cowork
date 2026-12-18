"""Accès à la base pour les poses du planning."""
from sqlalchemy import select

from ...models import PlanningPose
from ...socle.depot import Depot


class DepotPoses(Depot[PlanningPose]):
    modele = PlanningPose
    libelle = "Pose"

    def toutes(self) -> list[PlanningPose]:
        """Toutes les poses, dans l'ordre de création."""
        return list(self.db.scalars(select(PlanningPose).order_by(PlanningPose.id)))

    def terminees(self) -> list[PlanningPose]:
        """Poses dont les heures réelles sont saisies."""
        return list(self.db.scalars(select(PlanningPose).where(PlanningPose.heures_reelles.is_not(None))))

    def existe_pour_affaire(self, affaire_id: int) -> bool:
        """Vrai si l'affaire a déjà des poses : évite de les recréer à chaque signature."""
        return self.db.scalar(select(PlanningPose.id).where(PlanningPose.affaire_id == affaire_id).limit(1)) is not None
