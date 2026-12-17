from datetime import date

from fastapi import APIRouter, Depends, File, Response, UploadFile

from ... import schemas
from ...dependances import assistant_devis, service_affaires, service_notes
from .assistant import AssistantDevis
from .service import ServiceAffaires, ServiceNotes

router = APIRouter()


# ---------- Pipeline et fiches clients ----------
@router.get("/affaires", response_model=list[schemas.AffaireOut], tags=["Affaires"])
def lister_affaires(service: ServiceAffaires = Depends(service_affaires)):
    return service.lister()


@router.post("/affaires", response_model=schemas.AffaireOut, status_code=201, tags=["Affaires"])
def creer_affaire(entree: schemas.AffaireIn, service: ServiceAffaires = Depends(service_affaires)):
    return service.creer(entree)


@router.get("/affaires/{id}", response_model=schemas.AffaireDetailOut, tags=["Affaires"])
def detail_affaire(id: int, service: ServiceAffaires = Depends(service_affaires)):
    return service.detail(id)


@router.patch("/affaires/{id}/phase", response_model=schemas.AffaireOut, tags=["Affaires"])
def changer_phase(id: int, entree: schemas.PhaseIn, service: ServiceAffaires = Depends(service_affaires)):
    return service.changer_phase(id, entree.phase)


@router.patch("/affaires/{id}/contexte", response_model=schemas.AffaireOut, tags=["Affaires"])
def modifier_contexte(id: int, entree: schemas.ContexteIn, service: ServiceAffaires = Depends(service_affaires)):
    return service.modifier_contexte(id, entree)


@router.delete("/affaires/{id}", status_code=204, tags=["Affaires"])
def supprimer_affaire(id: int, service: ServiceAffaires = Depends(service_affaires)):
    """Refusée (409) si un devis de l'affaire est envoyé ou signé."""
    service.supprimer(id)
    return Response(status_code=204)


@router.get("/clients/{id}", response_model=schemas.ClientDetailOut, tags=["Affaires"])
def detail_client(id: int, service: ServiceAffaires = Depends(service_affaires)):
    return service.detail_client(id)


# ---------- Notes de chantier ----------
@router.post("/affaires/{id}/notes", response_model=schemas.NoteOut, status_code=201, tags=["Notes"])
def ajouter_note(id: int, entree: schemas.NoteIn, service: ServiceNotes = Depends(service_notes)):
    return service.ajouter(id, entree)


@router.put("/notes/{id}", response_model=schemas.NoteOut, tags=["Notes"])
def modifier_note(id: int, entree: schemas.NoteTexteIn, service: ServiceNotes = Depends(service_notes)):
    return service.modifier(id, entree.texte)


@router.delete("/notes/{id}", status_code=204, tags=["Notes"])
def supprimer_note(id: int, service: ServiceNotes = Depends(service_notes)):
    service.supprimer(id)
    return Response(status_code=204)


@router.post("/affaires/{id}/notes/photo", response_model=schemas.TexteProposeOut, tags=["Notes"])
async def lire_photo(id: int, fichier: UploadFile = File(...), service: ServiceNotes = Depends(service_notes)):
    """Photo d'une note manuscrite -> texte (OCR). Rien n'est enregistré avant la relecture de Bruno."""
    return await service.lire_photo(id, fichier)


@router.post("/affaires/{id}/notes/vocal", response_model=schemas.TexteProposeOut, tags=["Notes"])
async def lire_vocal(id: int, fichier: UploadFile = File(...), service: ServiceNotes = Depends(service_notes)):
    """Mémo vocal -> texte (Whisper sur Groq). Rien n'est enregistré avant la relecture de Bruno."""
    return await service.lire_vocal(id, fichier)


# ---------- Devis assisté ----------
@router.post("/affaires/{id}/brouillon-devis", response_model=schemas.BrouillonOut, tags=["Devis assisté"])
def brouillon_devis(id: int, entree: schemas.BrouillonIn, aujourdhui: date | None = None, copilote: bool = True,
                    assistant: AssistantDevis = Depends(assistant_devis)):
    """Le copilote lit les notes, le moteur chiffre. Les réponses de Bruno sont d'abord enregistrées dans l'affaire."""
    return assistant.brouillon(id, entree, aujourdhui or date.today(), copilote)


@router.post("/affaires/{id}/devis", response_model=schemas.DevisOut, status_code=201, tags=["Devis assisté"])
def valider_devis_affaire(id: int, entree: schemas.DevisAffaireIn, assistant: AssistantDevis = Depends(assistant_devis)):
    """Bruno a tout vérifié : le devis est chiffré par le moteur, validé, rattaché à l'affaire et ses notes."""
    return assistant.emettre(id, entree)
