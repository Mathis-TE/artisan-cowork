"""Routes HTTP du planning des poses."""
from fastapi import APIRouter, Depends, Response

from ... import schemas
from ...dependances import service_planning
from .service import ServicePlanning

router = APIRouter(tags=["Planning"])


@router.get("/crm/planning")
def planning_poses(service: ServicePlanning = Depends(service_planning)):
    """Poses prévues et réalisées : écarts d'heures par ouvrage et retours SAV."""
    return service.tableau()


@router.post("/crm/planning/poses", status_code=201)
def ajouter_pose(entree: schemas.PoseIn, service: ServicePlanning = Depends(service_planning)):
    """Ajoute une pose. Semaine vide : pose à planifier."""
    return service.ajouter(entree)


@router.put("/crm/planning/poses/{id}")
def modifier_pose(id: int, entree: schemas.PoseIn, service: ServicePlanning = Depends(service_planning)):
    """Modifie une pose (date, équipe, heures réelles, incident)."""
    return service.modifier(id, entree)


@router.delete("/crm/planning/poses/{id}", status_code=204)
def supprimer_pose(id: int, service: ServicePlanning = Depends(service_planning)):
    """Supprime une pose."""
    service.supprimer(id)
    return Response(status_code=204)
