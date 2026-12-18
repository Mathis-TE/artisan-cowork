"""Routes HTTP des devis : calcul à blanc, création, document client, validation et cycle de vie."""
from datetime import date

from fastapi import APIRouter, Depends, Response

from ... import schemas
from ...dependances import service_devis
from .service import ServiceDevis

router = APIRouter()


@router.post("/pre-devis/calculer", response_model=schemas.PreDevisOut, tags=["Pré-devis"])
def calculer_pre_devis(entree: schemas.PreDevisIn, aujourdhui: date | None = None,
                       service: ServiceDevis = Depends(service_devis)):
    """Chiffre un pré-devis. Rien n'est enregistré : c'est un calcul à blanc."""
    return service.chiffrer(entree, aujourdhui or date.today())


@router.get("/devis", response_model=list[schemas.DevisOut], tags=["Devis"])
def lister_devis(statut: schemas.StatutDevis | None = None, service: ServiceDevis = Depends(service_devis)):
    """Les devis, du plus récent au plus ancien, filtrables par statut."""
    return service.lister(statut)


@router.post("/devis", response_model=schemas.DevisOut, status_code=201, tags=["Devis"])
def creer_devis(entree: schemas.DevisCreate, service: ServiceDevis = Depends(service_devis)):
    """Enregistre un devis en brouillon, chiffré par le moteur. Il devra être validé avant envoi."""
    return service.creer_brouillon(entree)


@router.get("/devis/{numero}", response_model=schemas.DevisDetailOut, tags=["Devis"])
def detail_devis(numero: str, service: ServiceDevis = Depends(service_devis)):
    """Devis complet (lignes, ventilation TVA, mentions) pour éditer le document client."""
    return service.detail(numero)


@router.put("/devis/{numero}", response_model=schemas.DevisOut, tags=["Devis"])
def modifier_devis(numero: str, entree: schemas.DevisCreate, service: ServiceDevis = Depends(service_devis)):
    """Rechiffre le devis ; refusé (409) une fois envoyé. Un devis modifié doit être revalidé."""
    return service.modifier(numero, entree)


@router.delete("/devis/{numero}", status_code=204, tags=["Devis"])
def supprimer_devis(numero: str, service: ServiceDevis = Depends(service_devis)):
    """Supprime un devis jamais envoyé (brouillon, refusé). Refusé (409) sinon."""
    service.supprimer(numero)
    return Response(status_code=204)


@router.post("/devis/{numero}/valider", response_model=schemas.DevisOut, tags=["Devis"])
def valider_devis(numero: str, service: ServiceDevis = Depends(service_devis)):
    """Validation humaine par Bruno (garde-fou obligatoire avant tout envoi)."""
    return service.valider(numero)


@router.patch("/devis/{numero}/statut", response_model=schemas.DevisOut, tags=["Devis"])
def changer_statut(numero: str, entree: schemas.StatutIn, service: ServiceDevis = Depends(service_devis)):
    """Fait avancer le devis (envoyé, relancé, signé, refusé). Bloqué tant que Bruno ne l'a pas validé ; une
    transition non prévue répond 409.
    """
    return service.changer_statut(numero, entree.statut)


@router.patch("/devis/{numero}/attestation", response_model=schemas.DevisOut, tags=["Devis"])
def changer_attestation(numero: str, entree: schemas.AttestationIn, service: ServiceDevis = Depends(service_devis)):
    """Suivi de l'attestation de TVA réduite (reçue ou non du client)."""
    return service.changer_attestation(numero, entree.attestation_tva)
