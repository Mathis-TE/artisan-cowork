from datetime import date

from fastapi import APIRouter, Depends

from ... import schemas
from ...dependances import service_alertes
from .service import ServiceAlertes

router = APIRouter(tags=["Alertes"])


@router.get("/alertes", response_model=list[schemas.AlerteOut])
def lister_alertes(aujourdhui: date | None = None, service: ServiceAlertes = Depends(service_alertes)):
    return service.lister(aujourdhui or date.today())
