"""Mémo vocal -> texte avec Whisper sur Groq (clé GROQ_API_KEY, la même que le copilote)."""
import os
from abc import ABC, abstractmethod

from ..socle.erreurs import ServiceIndisponible
from .base import proteger


class Transcripteur(ABC):
    def transcrire(self, contenu: bytes, nom: str) -> str:
        return proteger(self.transcrire_brut, contenu, nom).strip()

    @abstractmethod
    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        ...


class WhisperGroq(Transcripteur):
    MODELE = "whisper-large-v3-turbo"

    def __init__(self, cle: str):
        self.cle = cle

    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        from groq import Groq

        return Groq(api_key=self.cle).audio.transcriptions.create(
            file=(nom, contenu), model=self.MODELE, language="fr").text


class TranscriptionNonConfiguree(Transcripteur):
    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        raise ServiceIndisponible("Transcription non configurée : ajoutez GROQ_API_KEY.")


def transcripteur_depuis_env() -> Transcripteur:
    cle = os.getenv("GROQ_API_KEY")
    return WhisperGroq(cle) if cle else TranscriptionNonConfiguree()
