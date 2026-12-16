"""Cycle d'une affaire : le devis et l'affaire restent d'accord, et une affaire signée arrive au planning.

- Devis signé (ou perdu) -> l'affaire passe en phase « signe » (ou « perdu »).
- Affaire signée (ou perdue) dans le pipeline -> son dernier devis validé suit.
- Affaire signée -> une pose « à planifier » par ligne du devis (heures du devis), une seule fois.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Affaire, Devis, PlanningPose


def dernier_devis(a: Affaire) -> Devis | None:
    return max(a.devis, key=lambda d: d.numero, default=None)


def planifier_affaire(db: Session, a: Affaire) -> int:
    """Crée les poses à planifier d'une affaire signée. Rien si elle en a déjà ou n'a pas de devis."""
    if db.scalar(select(PlanningPose.id).where(PlanningPose.affaire_id == a.id).limit(1)):
        return 0
    d = dernier_devis(a)
    if d is None:
        return 0
    adresse = ", ".join(x for x in (a.adresse, a.ville) if x)
    for l in d.lignes:
        db.add(PlanningPose(affaire_id=a.id, client_nom=a.client.nom, adresse=adresse,
                            ouvrage=l.produit.designation,  # les heures du devis couvrent déjà la quantité
                            heures_prevues=l.heures_pose))
    return len(d.lignes)


def apres_statut_devis(db: Session, d: Devis) -> None:
    a = d.affaire
    if a is None or d is not dernier_devis(a):
        return
    if d.statut == "signe":
        a.phase = "signe"
        planifier_affaire(db, a)
    elif d.statut == "perdu":
        a.phase = "perdu"


def apres_phase_affaire(db: Session, a: Affaire) -> None:
    d = dernier_devis(a)
    if a.phase == "signe":
        if d is not None and d.valide_par_bruno and d.statut != "signe":
            d.statut = "signe"
        planifier_affaire(db, a)
    elif a.phase == "perdu" and d is not None and d.statut not in ("signe", "perdu"):
        d.statut = "perdu"
