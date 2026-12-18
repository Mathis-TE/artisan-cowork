"""Mémo vocal -> texte avec Whisper sur Groq (clé GROQ_API_KEY, la même que le copilote)."""
import os
from abc import ABC, abstractmethod

from ..socle.erreurs import ServiceIndisponible
from .base import proteger


class Transcripteur(ABC):
    """Interface de la transcription : les services ne connaissent qu'elle. Une sous-classe implémente
    `transcrire_brut`.
    """
    def transcrire(self, contenu: bytes, nom: str) -> str:
        """Texte du mémo vocal, avec gestion des erreurs du fournisseur."""
        return proteger(self.transcrire_brut, contenu, nom).strip()

    @abstractmethod
    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        """Appel au fournisseur, sans protection."""
        ...


class WhisperGroq(Transcripteur):
    """Transcription par Whisper sur Groq, en français."""
    MODELE = "whisper-large-v3-turbo"

    def __init__(self, cle: str):
        self.cle = cle

    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        from groq import Groq

        return Groq(api_key=self.cle).audio.transcriptions.create(
            file=(nom, contenu), model=self.MODELE, language="fr").text


class TranscriptionNonConfiguree(Transcripteur):
    """Transcripteur utilisé quand GROQ_API_KEY manque : chaque appel répond 503 avec la marche à suivre."""
    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        raise ServiceIndisponible("Transcription non configurée : ajoutez GROQ_API_KEY.")


def transcripteur_depuis_env() -> Transcripteur:
    """Fabrique : WhisperGroq si la clé Groq est présente, sinon TranscriptionNonConfiguree."""
    cle = os.getenv("GROQ_API_KEY")
    return WhisperGroq(cle) if cle else TranscriptionNonConfiguree()
