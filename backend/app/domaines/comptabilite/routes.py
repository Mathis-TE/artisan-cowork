"""Routes HTTP de la comptabilité : synthèse et import de l'export du cabinet."""
from fastapi import APIRouter, Depends, File, UploadFile

from ...dependances import service_comptabilite
from .service import ServiceComptabilite

router = APIRouter(tags=["Comptabilité"])


@router.get("/comptabilite/synthese")
def synthese_comptabilite(service: ServiceComptabilite = Depends(service_comptabilite)):
    """Synthèse de l'année : facturé, encaissé, achats, TVA et marge par chantier."""
    return service.synthese()


@router.post("/comptabilite/import-csv")
async def importer_csv(fichier: UploadFile = File(...), service: ServiceComptabilite = Depends(service_comptabilite)):
    """Import de l'export du cabinet comptable. Les écritures déjà présentes sont ignorées."""
    return service.importer_csv(await fichier.read(), fichier.filename or "export.csv")
