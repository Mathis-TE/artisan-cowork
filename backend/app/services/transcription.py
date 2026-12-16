"""Mémo vocal -> texte avec Whisper sur Groq (clé GROQ_API_KEY, la même que le copilote)."""
import os

from . import ServiceIndisponible

MODELE_TRANSCRIPTION = "whisper-large-v3-turbo"


def transcrire(contenu: bytes, nom: str) -> str:
    cle = os.getenv("GROQ_API_KEY")
    if not cle:
        raise ServiceIndisponible("Transcription non configurée : ajoutez GROQ_API_KEY.")
    from groq import Groq

    r = Groq(api_key=cle).audio.transcriptions.create(file=(nom, contenu), model=MODELE_TRANSCRIPTION, language="fr")
    return r.text.strip()
