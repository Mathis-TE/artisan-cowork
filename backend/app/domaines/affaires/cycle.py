"""Cycle d'une affaire : le devis et l'affaire restent d'accord, et une affaire signée arrive au planning.

- Devis signé (ou perdu) -> l'affaire passe en phase « signe » (ou « perdu »).
- Affaire signée (ou perdue) dans le pipeline -> son dernier devis validé suit.
- Affaire signée -> une pose « à planifier » par ligne du devis (heures du devis), une seule fois.
"""
from sqlalchemy.orm import Session

from ...models import Affaire, Devis, PlanningPose
from ..planning.depots import DepotPoses


def dernier_devis(a: Affaire) -> Devis | None:
    """Le devis le plus récent de l'affaire (plus grand numéro), ou None."""
    return max(a.devis, key=lambda d: d.numero, default=None)


class CycleAffaire:
    """Garde l'affaire et son dernier devis cohérents, dans les deux sens, et crée les poses à la signature."""
    def __init__(self, db: Session):
        self.poses = DepotPoses(db)

    def apres_statut_devis(self, d: Devis) -> None:
        """Appelé quand le statut d'un devis change : l'affaire suit, si c'est bien son dernier devis."""
        a = d.affaire
        if a is None or d is not dernier_devis(a):
            return
        if d.statut == "signe":
            a.phase = "signe"
            self.planifier(a)
        elif d.statut == "refuse":
            a.phase = "perdu"

    def apres_phase_affaire(self, a: Affaire) -> None:
        """Appelé quand Bruno déplace l'affaire dans le pipeline : le dernier devis suit (seulement s'il a été
        validé par Bruno pour la signature).
        """
        d = dernier_devis(a)
        if a.phase == "signe":
            if d is not None and d.valide_par_bruno and d.statut != "signe":
                d.statut = "signe"
            self.planifier(a)
        elif a.phase == "perdu" and d is not None and d.statut not in ("signe", "refuse"):
            d.statut = "refuse"

    def planifier(self, a: Affaire) -> int:
        """Crée les poses à planifier d'une affaire signée. Rien si elle en a déjà ou n'a pas de devis."""
        d = dernier_devis(a)
        if d is None or self.poses.existe_pour_affaire(a.id):
            return 0
        adresse = ", ".join(x for x in (a.adresse, a.ville) if x)
        for l in d.lignes:
            self.poses.ajouter(PlanningPose(affaire_id=a.id, client_nom=a.client.nom, adresse=adresse,
                                            ouvrage=l.produit.designation,  # les heures du devis couvrent la quantité
                                            heures_prevues=l.heures_pose))
        return len(d.lignes)
