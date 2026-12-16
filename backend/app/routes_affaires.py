"""Suivi commercial de Bruno : pipeline des affaires, fiches clients et notes de chantier."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import schemas
from .database import get_db
from .models import CHAMPS_CONTEXTE, Affaire, Client, Note

router = APIRouter()


def affaire_out(a: Affaire) -> schemas.AffaireOut:
    dernier = max(a.devis, key=lambda d: d.numero, default=None)
    return schemas.AffaireOut(
        id=a.id, client_id=a.client_id, client_nom=a.client.nom, titre=a.titre, adresse=a.adresse, ville=a.ville,
        phase=a.phase, budget_ht=a.budget_ht, echeance=a.echeance, nb_notes=len(a.notes),
        devis_numero=dernier.numero if dernier else None, devis_statut=dernier.statut if dernier else None,
        **{c: getattr(a, c) for c in CHAMPS_CONTEXTE},
    )


def affaire_ou_404(id: int, db: Session) -> Affaire:
    a = db.get(Affaire, id)
    if not a:
        raise HTTPException(404, f"Affaire introuvable : {id}")
    return a


def _note_ou_404(id: int, db: Session) -> Note:
    n = db.get(Note, id)
    if not n:
        raise HTTPException(404, f"Note introuvable : {id}")
    return n


@router.get("/affaires", response_model=list[schemas.AffaireOut], tags=["Affaires"])
def lister_affaires(db: Session = Depends(get_db)):
    q = select(Affaire).options(selectinload(Affaire.client), selectinload(Affaire.notes),
                                selectinload(Affaire.devis)).order_by(Affaire.cree_le.desc(), Affaire.id.desc())
    return [affaire_out(a) for a in db.scalars(q)]


@router.post("/affaires", response_model=schemas.AffaireOut, status_code=201, tags=["Affaires"])
def creer_affaire(payload: schemas.AffaireIn, db: Session = Depends(get_db)):
    nom = payload.client_nom.strip()
    client = db.scalar(select(Client).where(Client.nom == nom)) or Client(nom=nom, type_client=payload.type_client)
    a = Affaire(client=client, **payload.model_dump(exclude={"client_nom", "type_client"}))
    db.add(a)
    db.commit()
    return affaire_out(a)


@router.get("/affaires/{id}", response_model=schemas.AffaireDetailOut, tags=["Affaires"])
def detail_affaire(id: int, db: Session = Depends(get_db)):
    a = affaire_ou_404(id, db)
    return schemas.AffaireDetailOut(
        **affaire_out(a).model_dump(), notes=[schemas.NoteOut.model_validate(n) for n in a.notes],
        devis=[schemas.DevisOut.model_validate(d) for d in sorted(a.devis, key=lambda d: d.numero)],
    )


@router.patch("/affaires/{id}/phase", response_model=schemas.AffaireOut, tags=["Affaires"])
def changer_phase(id: int, payload: schemas.PhaseIn, db: Session = Depends(get_db)):
    a = affaire_ou_404(id, db)
    a.phase = payload.phase
    db.commit()
    return affaire_out(a)


def appliquer_contexte(a: Affaire, payload: schemas.ContexteIn) -> None:
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(a, champ, valeur)


@router.patch("/affaires/{id}/contexte", response_model=schemas.AffaireOut, tags=["Affaires"])
def modifier_contexte(id: int, payload: schemas.ContexteIn, db: Session = Depends(get_db)):
    a = affaire_ou_404(id, db)
    appliquer_contexte(a, payload)
    db.commit()
    return affaire_out(a)


@router.get("/clients/{id}", response_model=schemas.ClientDetailOut, tags=["Affaires"])
def detail_client(id: int, db: Session = Depends(get_db)):
    c = db.get(Client, id)
    if not c:
        raise HTTPException(404, f"Client introuvable : {id}")
    return schemas.ClientDetailOut(id=c.id, nom=c.nom, type_client=c.type_client, telephone=c.telephone,
                                   email=c.email, affaires=[affaire_out(a) for a in c.affaires])


@router.post("/affaires/{id}/notes", response_model=schemas.NoteOut, status_code=201, tags=["Notes"])
def ajouter_note(id: int, payload: schemas.NoteIn, db: Session = Depends(get_db)):
    a = affaire_ou_404(id, db)
    n = Note(origine=payload.origine, texte=payload.texte.strip(), fichier=payload.fichier)
    a.notes.append(n)
    db.commit()
    return n


@router.put("/notes/{id}", response_model=schemas.NoteOut, tags=["Notes"])
def modifier_note(id: int, payload: schemas.NoteTexteIn, db: Session = Depends(get_db)):
    n = _note_ou_404(id, db)
    n.texte = payload.texte.strip()
    db.commit()
    return n


@router.delete("/notes/{id}", status_code=204, tags=["Notes"])
def supprimer_note(id: int, db: Session = Depends(get_db)):
    n = _note_ou_404(id, db)
    n.affaire.notes.remove(n)
    db.delete(n)
    db.commit()
    return Response(status_code=204)
