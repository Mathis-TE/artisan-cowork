"""Routes HTTP du graphe et du copilote.

Les routes /graphe appellent directement les outils du copilote, sans LLM : utile pour vérifier une réponse ou
déboguer un outil depuis http://localhost:8000/docs.
"""
from datetime import date

from fastapi import APIRouter, Depends, Query

from ... import schemas
from ...dependances import service_copilote, service_graphe
from .service import ServiceCopilote, ServiceGraphe

router = APIRouter()


# ---------- Graphe : réponses déterministes et sourcées ----------
@router.get("/graphe/catalogue", tags=["Graphe"])
def graphe_catalogue(graphe: ServiceGraphe = Depends(service_graphe)):
    """Liste courte des produits du graphe."""
    return graphe.outil("catalogue")


@router.get("/graphe/produits/{ref}", tags=["Graphe"])
def graphe_produit(ref: str, aujourdhui: date | None = None, graphe: ServiceGraphe = Depends(service_graphe)):
    """Fiche d'un produit : caractéristiques, éligibilités RGE, accord fournisseur et sources."""
    return graphe.outil("fiche_produit", aujourdhui, ref=ref)


@router.get("/graphe/tva", tags=["Graphe"])
def graphe_tva(ref: str, contextes: list[str] = Query(default=[]), graphe: ServiceGraphe = Depends(service_graphe)):
    """Ex. /api/graphe/tva?ref=KL-BAIE-ALU-02&contextes=logement_plus_2_ans"""
    return graphe.outil("regle_tva", ref=ref, contextes=contextes)


@router.get("/graphe/majorations", tags=["Graphe"])
def graphe_majorations(contraintes: list[str] = Query(default=[]), graphe: ServiceGraphe = Depends(service_graphe)):
    """Majorations déclenchées par des contraintes de chantier, ex. ?contraintes=etage_sans_ascenseur."""
    return graphe.outil("majorations", contraintes=contraintes)


@router.get("/graphe/accords", tags=["Graphe"])
def graphe_accords(aujourdhui: date | None = None, graphe: ServiceGraphe = Depends(service_graphe)):
    """Accords fournisseurs et leur état à la date donnée."""
    return graphe.outil("accords_fournisseurs", aujourdhui)


@router.get("/graphe/regles/{code}", tags=["Graphe"])
def graphe_regle(code: str, graphe: ServiceGraphe = Depends(service_graphe)):
    """Détail d'une règle et de ses liens dans le graphe."""
    return graphe.outil("detail_regle", code=code)


# ---------- Copilote : question en français, réponse sourcée ----------
@router.post("/copilote/question", response_model=schemas.ReponseOut, tags=["Copilote"])
def copilote_question(entree: schemas.QuestionIn, aujourdhui: date | None = None,
                      copilote: ServiceCopilote = Depends(service_copilote)):
    """Le LLM répond en appelant le graphe. `sources` liste ce que les outils ont réellement renvoyé."""
    return copilote.question(entree, aujourdhui or date.today())
