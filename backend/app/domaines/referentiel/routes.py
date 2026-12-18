"""Routes HTTP du référentiel : catalogue, règles et accords fournisseurs."""
from datetime import date

from fastapi import APIRouter, Depends, Response

from ... import schemas
from ...dependances import service_accords, service_catalogue
from .service import ServiceAccords, ServiceCatalogue

router = APIRouter(tags=["Référentiel"])


@router.get("/produits", response_model=list[schemas.ProduitOut])
def lister_produits(categorie: str | None = None, service: ServiceCatalogue = Depends(service_catalogue)):
    """Catalogue, éventuellement filtré par catégorie."""
    return service.lister(categorie)


@router.get("/regles", response_model=list[schemas.RegleOut])
def lister_regles(service: ServiceCatalogue = Depends(service_catalogue)):
    """Règles RGE, TVA et majorations du référentiel."""
    return service.lister_regles()


@router.get("/referentiel/choix", response_model=schemas.ChoixReferentielOut)
def choix_referentiel(service: ServiceCatalogue = Depends(service_catalogue)):
    """Listes déroulantes du formulaire produit (catégories et fournisseurs)."""
    return service.choix()


@router.post("/produits", response_model=schemas.ProduitOut, status_code=201)
def ajouter_produit(entree: schemas.ProduitIn, service: ServiceCatalogue = Depends(service_catalogue)):
    """Ajoute un produit ; le graphe du copilote est mis à jour dans la même opération."""
    return service.ajouter(entree)


@router.put("/produits/{ref}", response_model=schemas.ProduitOut)
def modifier_produit(ref: str, entree: schemas.ProduitMaj, service: ServiceCatalogue = Depends(service_catalogue)):
    """Modifie un produit ; le graphe du copilote suit."""
    return service.modifier(ref, entree)


@router.delete("/produits/{ref}", status_code=204)
def supprimer_produit(ref: str, service: ServiceCatalogue = Depends(service_catalogue)):
    """Supprime un produit jamais utilisé dans un devis ou une facture (409 sinon)."""
    service.supprimer(ref)
    return Response(status_code=204)


@router.get("/accords", response_model=list[schemas.AccordOut])
def lister_accords(aujourdhui: date | None = None, service: ServiceAccords = Depends(service_accords)):
    """Accords fournisseurs, avec leur état à la date donnée (aujourd'hui par défaut)."""
    return service.lister(aujourdhui or date.today())


@router.put("/accords/{id}", response_model=schemas.AccordModifieOut)
def modifier_accord(id: int, entree: schemas.AccordIn, service: ServiceAccords = Depends(service_accords)):
    """Renégociation d'un accord fournisseur."""
    return service.modifier(id, entree)
