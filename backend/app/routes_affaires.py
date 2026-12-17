"""Suivi commercial de Bruno : pipeline des affaires, fiches clients et notes de chantier."""
import json
from datetime import date

import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import schemas
from .copilote.extraction_notes import appelant_depuis_chat
from .cycle_affaire import apres_phase_affaire
from .copilote.llm import LLMNonConfigure
from .database import get_db
from .devis_assiste import construire_brouillon
from .models import CHAMPS_CONTEXTE, Affaire, Client, Devis, Note
from .routes import VERROU_NUMEROTATION, _appliquer_chiffrage, _prochain_numero
from .services import ServiceIndisponible, dossier_uploads
from .services.ocr import lire_image
from .services.transcription import transcrire

log = logging.getLogger(__name__)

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
    apres_phase_affaire(db, a)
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


# ---------- Devis assisté ----------
def chat_optionnel():
    """Le modèle du copilote, ou None s'il n'est pas configuré : l'extraction bascule alors sur le repli."""
    from .routes_copilote import _chat

    try:
        return _chat()
    except LLMNonConfigure:
        return None


def _notes_de(a: Affaire, ids: list[int] | None) -> list[Note]:
    if ids is None:  # non précisé : toutes les notes ; une liste vide veut dire « aucune »
        return list(a.notes)
    a_moi = {n.id: n for n in a.notes}
    etrangeres = [i for i in ids if i not in a_moi]
    if etrangeres:
        raise HTTPException(422, f"Notes absentes de cette affaire : {', '.join(map(str, etrangeres))}")
    return [a_moi[i] for i in ids]


@router.post("/affaires/{id}/brouillon-devis", response_model=schemas.BrouillonOut, tags=["Devis assisté"])
def brouillon_devis(id: int, payload: schemas.BrouillonIn, aujourdhui: date | None = None, copilote: bool = True,
                    db: Session = Depends(get_db), chat=Depends(chat_optionnel)):
    """Le copilote lit les notes, le moteur chiffre. Les réponses de Bruno sont d'abord enregistrées dans l'affaire."""
    a = affaire_ou_404(id, db)
    notes = _notes_de(a, payload.notes_ids)
    if payload.reponses:
        appliquer_contexte(a, payload.reponses)
        db.commit()
    appeler = appelant_depuis_chat(chat) if chat is not None and copilote else None
    try:
        return construire_brouillon(db, a, notes, payload.complement, appeler, aujourdhui or date.today(),
                                    payload.extraction)
    except ValidationError as e:
        raise HTTPException(422, "Extraction précédente illisible : régénérez le devis.") from e


@router.post("/affaires/{id}/devis", response_model=schemas.DevisOut, status_code=201, tags=["Devis assisté"])
def valider_devis_affaire(id: int, payload: schemas.DevisAffaireIn, db: Session = Depends(get_db)):
    """Bruno a tout vérifié : le devis est chiffré par le moteur, validé, rattaché à l'affaire et ses notes."""
    a = affaire_ou_404(id, db)
    notes = _notes_de(a, payload.notes_ids)
    appliquer_contexte(a, payload.contexte)
    if a.logement_plus_2ans is None or a.local_pro is None:
        db.rollback()
        raise HTTPException(409, "Contexte TVA incomplet : répondez aux questions avant de valider.")
    pre_devis = payload.pre_devis.model_copy(update={"logement_plus_2ans": a.logement_plus_2ans,
                                                     "local_pro": a.local_pro})
    with VERROU_NUMEROTATION:
        d = Devis(numero=_prochain_numero(db, date.today().year), date_emission=date.today(), statut="envoye",
                  attestation_tva="non_applicable", valide_par_bruno=True,
                  notes_ids=json.dumps([n.id for n in notes]))
        with db.no_autoflush:  # le chiffrage interroge la base : pas d'écriture d'un devis encore incomplet
            _appliquer_chiffrage(d, schemas.DevisCreate(client=a.client.nom, ville=a.ville,
                                                        objet=payload.objet or a.titre, pre_devis=pre_devis), db)
        d.affaire = a
        db.add(d)
        a.phase = "devis_envoye"
        db.commit()
    return d


# ---------- Notes par photo et par la voix : le texte est proposé, Bruno le relit avant de l'enregistrer ----------
IMAGES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
AUDIOS = {"audio/webm": ".webm", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/mpeg": ".mp3",
          "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/ogg": ".ogg"}


async def _lire_envoi(fichier: UploadFile, formats: dict[str, str], max_mo: int) -> tuple[bytes, str, str]:
    mime = (fichier.content_type or "").split(";")[0].strip().lower()
    if mime not in formats:
        raise HTTPException(415, f"Format non pris en charge : {mime or 'inconnu'}.")
    contenu = await fichier.read()
    if len(contenu) > max_mo * 1024 * 1024:
        raise HTTPException(413, f"Fichier trop lourd (maximum {max_mo} Mo).")
    if not contenu:
        raise HTTPException(400, "Fichier vide.")
    nom = f"{uuid.uuid4().hex[:12]}{formats[mime]}"
    (dossier_uploads() / nom).write_bytes(contenu)
    return contenu, mime, nom


def _appeler_service(appel, *args) -> str:
    try:
        return appel(*args)
    except ServiceIndisponible as e:
        raise HTTPException(503, str(e)) from e
    except Exception as e:  # erreur réseau ou réponse du fournisseur : pas de trace Python côté navigateur
        log.warning("Service externe en erreur : %s", e)
        raise HTTPException(502, "Le service a renvoyé une erreur.") from e


@router.post("/affaires/{id}/notes/photo", response_model=schemas.TexteProposeOut, tags=["Notes"])
async def lire_photo(id: int, fichier: UploadFile = File(...), db: Session = Depends(get_db)):
    """Photo d'une note manuscrite -> texte (Mistral OCR). Rien n'est enregistré avant la relecture de Bruno."""
    affaire_ou_404(id, db)
    contenu, mime, nom = await _lire_envoi(fichier, IMAGES, 10)
    return schemas.TexteProposeOut(texte=_appeler_service(lire_image, contenu, mime), fichier=nom)


@router.post("/affaires/{id}/notes/vocal", response_model=schemas.TexteProposeOut, tags=["Notes"])
async def lire_vocal(id: int, fichier: UploadFile = File(...), db: Session = Depends(get_db)):
    """Mémo vocal -> texte (Whisper sur Groq). Rien n'est enregistré avant la relecture de Bruno."""
    affaire_ou_404(id, db)
    contenu, _, nom = await _lire_envoi(fichier, AUDIOS, 25)
    return schemas.TexteProposeOut(texte=_appeler_service(transcrire, contenu, Path(nom).name), fichier=nom)
