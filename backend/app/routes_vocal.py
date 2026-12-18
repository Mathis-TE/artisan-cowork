"""Devis vocal : audio du commercial -> transcription (Whisper) -> pré-devis (LLM) -> devis brouillon (moteur)."""
from functools import lru_cache
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas
from .copilote.llm import LLMNonConfigure, nom_modele
from .database import get_db
from .models import Produit, Regle
from .domaines.devis.service import ServiceDevis
from .vocal import stt
from .vocal.erreurs import erreurs_llm
from .vocal.extraction import ProduitCatalogue, controler, creer_chat_devis, extraire

router = APIRouter(prefix="/vocal", tags=["Devis vocal"])

TAILLE_MAX = 25 * 1024 * 1024  # limite de l'API de transcription de Groq
FORMATS = {".flac", ".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".ogg", ".opus", ".wav", ".webm"}

Transcripteur = Callable[[bytes, str], stt.Transcription]


def get_transcripteur() -> Transcripteur:
    """Dépendance FastAPI : la fonction de transcription, ou 503 si aucun fournisseur n'est configuré."""
    try:
        stt.verifier_configuration()
    except stt.STTNonConfigure as e:
        raise HTTPException(503, str(e)) from e
    return stt.transcrire


@lru_cache
def _chat_devis() -> BaseChatModel:
    """Modèle de chat qui rédige le pré-devis, créé une seule fois."""
    return creer_chat_devis()


def get_chat_devis() -> BaseChatModel:
    """Dépendance FastAPI : le modèle de chat du devis vocal, ou 503 s'il n'est pas configuré."""
    try:
        return _chat_devis()
    except LLMNonConfigure as e:
        raise HTTPException(503, str(e)) from e


class TranscriptionOut(BaseModel):
    """Texte transcrit et modèle qui l'a produit."""
    transcription: str
    modele_stt: str


class TranscriptionIn(BaseModel):
    """Transcription envoyée pour rédiger le devis, éventuellement corrigée à la main par l'utilisateur."""
    transcription: str = Field(min_length=1, max_length=20000)
    modele_stt: str | None = None


class LigneVocaleOut(BaseModel):
    """Ligne retenue, avec le passage entendu qui la justifie."""
    ref_produit: str
    designation: str
    quantite: int
    entendu: str


class DevisVocalOut(BaseModel):
    """Résultat du devis vocal : ce que le LLM a compris, les points à vérifier et le devis brouillon chiffré."""
    transcription: str
    modele_stt: str | None
    modele_llm: str
    client: str
    ville: str
    objet: str
    lignes: list[LigneVocaleOut]
    majorations_chantier: list[str]
    logement_plus_2ans: bool
    local_pro: bool
    zones_ombre: list[str]
    devis: schemas.DevisOut | None  # None si aucun produit du catalogue n'a été reconnu


def _transcrire(audio: UploadFile, transcripteur: Transcripteur) -> stt.Transcription:
    """Contrôle le fichier (format, taille, contenu) puis le transcrit."""
    nom = audio.filename or "memo.webm"
    if Path(nom).suffix.lower() not in FORMATS:
        raise HTTPException(415, f"Format audio non pris en charge ({nom}). Formats : {', '.join(sorted(FORMATS))}.")
    contenu = audio.file.read(TAILLE_MAX + 1)
    if len(contenu) > TAILLE_MAX:
        raise HTTPException(413, "Fichier audio trop lourd (25 Mo maximum).")
    if not contenu:
        raise HTTPException(422, "Fichier audio vide.")
    with erreurs_llm():
        try:
            t = transcripteur(contenu, nom)
        except stt.STTNonConfigure as e:  # faster-whisper absent, par exemple
            raise HTTPException(503, str(e)) from e
    if not t.texte:
        raise HTTPException(422, "Aucune parole reconnue dans l'enregistrement.")
    return t


def _rediger(transcription: str, modele_stt: str | None, db: Session, chat: BaseChatModel) -> DevisVocalOut:
    """Transcription -> pré-devis (LLM) -> contrôles -> devis brouillon chiffré par le moteur."""
    produits = {p.ref: p for p in db.scalars(select(Produit).order_by(Produit.ref))}
    catalogue = [ProduitCatalogue(p.ref, p.designation, p.categorie, p.dimensions) for p in produits.values()]
    majorations = {r.code: r.condition for r in db.scalars(select(Regle).where(Regle.code.like("MAJ-%")))}
    with erreurs_llm(chat):
        try:
            extrait = extraire(transcription, chat, catalogue, majorations)
        except ValueError as e:  # sortie structurée invalide ou absente
            raise HTTPException(502, f"Le LLM n'a pas su rédiger le pré-devis : {e}") from e
    v = controler(extrait, catalogue, majorations)

    devis = None
    if v.lignes:
        objet = v.objet or ", ".join(f"{produits[l.ref_produit].designation} ×{l.quantite}" for l in v.lignes)
        devis = ServiceDevis(db).creer_brouillon(schemas.DevisCreate(
            client=v.client, ville=v.ville, objet=objet[:200],
            pre_devis=schemas.PreDevisIn(
                lignes=[schemas.LigneIn(ref_produit=l.ref_produit, quantite=l.quantite) for l in v.lignes],
                majorations_chantier=v.majorations_chantier, logement_plus_2ans=v.logement_plus_2ans,
                local_pro=v.local_pro,
            ),
        ))
    else:
        v.zones_ombre.append("Aucun produit du catalogue reconnu : pas de devis créé.")
    return DevisVocalOut(
        transcription=transcription, modele_stt=modele_stt, modele_llm=nom_modele(chat), client=v.client,
        ville=v.ville, objet=devis.objet if devis else v.objet,
        lignes=[LigneVocaleOut(ref_produit=l.ref_produit, designation=produits[l.ref_produit].designation,
                               quantite=l.quantite, entendu=l.entendu) for l in v.lignes],
        majorations_chantier=v.majorations_chantier, logement_plus_2ans=v.logement_plus_2ans, local_pro=v.local_pro,
        zones_ombre=v.zones_ombre, devis=schemas.DevisOut.model_validate(devis) if devis else None,
    )


@router.post("/transcrire", response_model=TranscriptionOut)
def transcrire_audio(audio: UploadFile = File(...), transcripteur: Transcripteur = Depends(get_transcripteur)):
    """Étape 1 : transcription du mémo vocal par Whisper (rien n'est enregistré)."""
    t = _transcrire(audio, transcripteur)
    return TranscriptionOut(transcription=t.texte, modele_stt=t.modele)


@router.post("/devis", response_model=DevisVocalOut, status_code=201)
def devis_depuis_transcription(payload: TranscriptionIn, db: Session = Depends(get_db),
                               chat: BaseChatModel = Depends(get_chat_devis)):
    """Étape 2 : un LLM lit la transcription et remplit le pré-devis ; le moteur le chiffre et l'enregistre
    en brouillon (à valider par Bruno). Sert aussi à régénérer après correction de la transcription."""
    return _rediger(payload.transcription, payload.modele_stt, db, chat)


@router.post("/audio-vers-devis", response_model=DevisVocalOut, status_code=201)
def audio_vers_devis(audio: UploadFile = File(...), db: Session = Depends(get_db),
                     transcripteur: Transcripteur = Depends(get_transcripteur),
                     chat: BaseChatModel = Depends(get_chat_devis)):
    """Les deux étapes en un appel : audio -> transcription -> devis brouillon."""
    t = _transcrire(audio, transcripteur)
    return _rediger(t.texte, t.modele, db, chat)
