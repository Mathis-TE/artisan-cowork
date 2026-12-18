"""Routes HTTP des factures fournisseurs."""
from fastapi import APIRouter, Depends, File, UploadFile

from ...dependances import service_factures
from .service import ServiceFactures

router = APIRouter(tags=["Factures fournisseurs"])


@router.get("/factures-fournisseurs")
def lister_factures(service: ServiceFactures = Depends(service_factures)):
    """Factures scannées, les plus récentes d'abord, avec leur état en comptabilité."""
    return service.lister()


@router.post("/factures-fournisseurs/scanner", status_code=201)
async def scanner_facture(fichier: UploadFile = File(...), service: ServiceFactures = Depends(service_factures)):
    """Photo de facture -> OCR -> lecture structurée par le copilote -> contrôle du calcul et des prix négociés."""
    return await service.scanner(fichier)
