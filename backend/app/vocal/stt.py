"""Transcription des mémos vocaux (speech-to-text).

- STT_FOURNISSEUR   groq (par défaut : Whisper hébergé par Groq, même clé GROQ_API_KEY que le copilote),
                    gemini (modèle multimodal de Google, clé GEMINI_API_KEY)
                    ou local (faster-whisper sur la machine, sans clé : pip install faster-whisper)
- STT_MODEL         whisper-large-v3-turbo pour Groq, GEMINI_STT_MODEL ou gemini-2.5-flash pour Gemini,
                    small pour faster-whisper
"""
import io
import os
from dataclasses import dataclass
from functools import lru_cache

MODELES_PAR_DEFAUT = {"groq": "whisper-large-v3-turbo", "gemini": "gemini-2.5-flash", "local": "small"}
TYPES_MIME = {".flac": "audio/flac", ".mp3": "audio/mp3", ".mpga": "audio/mpeg", ".mpeg": "audio/mpeg",
              ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".ogg": "audio/ogg", ".opus": "audio/ogg",
              ".wav": "audio/wav", ".webm": "audio/webm"}

# Indice donné à Whisper : le vocabulaire du métier, mal reconnu sans contexte.
VOCABULAIRE = (
    "Mémo de visite de chantier, Ateliers Michel, menuiserie. Fenêtre 2 vantaux, oscillo-battant, porte-fenêtre, "
    "baie coulissante, galandage, porte d'entrée, volet roulant électrique, volet battant, Somfy, Bubendorff, "
    "PVC, alu, chêne, mélèze, RAL 7016, dépose, dormant, rez-de-chaussée, TVA 5,5."
)


class STTNonConfigure(RuntimeError):
    """La transcription ne peut pas aboutir : fournisseur inconnu, clé absente ou faster-whisper non installé."""
    pass


@dataclass
class Transcription:
    """Texte transcrit et nom du modèle utilisé."""
    texte: str
    modele: str


def fournisseur() -> str:
    """Fournisseur de transcription choisi par STT_FOURNISSEUR (groq par défaut)."""
    nom = os.getenv("STT_FOURNISSEUR", "groq").strip().lower() or "groq"
    if nom not in MODELES_PAR_DEFAUT:
        raise STTNonConfigure(f"STT_FOURNISSEUR inconnu : {nom!r} (attendu : groq, gemini ou local).")
    return nom


def verifier_configuration() -> None:
    """Lève STTNonConfigure avant de recevoir l'audio si la transcription ne peut pas aboutir."""
    if fournisseur() == "gemini" and not os.getenv("GEMINI_API_KEY"):
        raise STTNonConfigure("Transcription non configurée : définissez GEMINI_API_KEY (voir .env.example).")
    if fournisseur() == "groq" and not os.getenv("GROQ_API_KEY"):
        raise STTNonConfigure("Transcription non configurée : définissez GROQ_API_KEY, "
                              "ou STT_FOURNISSEUR=local avec faster-whisper installé (voir .env.example).")


def transcrire(audio: bytes, nom_fichier: str) -> Transcription:
    """Transcrit l'audio en français avec le fournisseur configuré. Le vocabulaire du métier est passé en indice."""
    verifier_configuration()
    nom = fournisseur()
    modele = os.getenv("STT_MODEL") or (nom == "gemini" and os.getenv("GEMINI_STT_MODEL")) or MODELES_PAR_DEFAUT[nom]
    if nom == "gemini":
        return _transcrire_gemini(audio, nom_fichier, modele)
    if nom == "groq":
        from groq import Groq

        client = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=120, max_retries=1)
        r = client.audio.transcriptions.create(file=(nom_fichier, audio), model=modele, language="fr",
                                               prompt=VOCABULAIRE, temperature=0)
        return Transcription(texte=r.text.strip(), modele=modele)

    segments, _ = _whisper_local(modele).transcribe(io.BytesIO(audio), language="fr", initial_prompt=VOCABULAIRE)
    return Transcription(texte=" ".join(s.text.strip() for s in segments).strip(), modele=f"faster-whisper {modele}")


CONSIGNE_GEMINI = (
    "Transcris mot pour mot ce mémo vocal en français. Réponds uniquement par la transcription, sans titre, "
    "sans commentaire ni horodatage. Garde les hésitations et les noms propres tels qu'ils sont prononcés. "
    f"Contexte : {VOCABULAIRE}"
)


def _transcrire_gemini(audio: bytes, nom_fichier: str, modele: str) -> Transcription:
    """Transcription par Gemini : l'audio est envoyé avec une consigne de transcription mot pour mot."""
    from pathlib import Path

    from google import genai
    from google.genai import types

    mime = TYPES_MIME.get(Path(nom_fichier).suffix.lower(), "audio/webm")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options=types.HttpOptions(timeout=120_000))
    r = client.models.generate_content(
        model=modele, contents=[types.Part.from_bytes(data=audio, mime_type=mime), CONSIGNE_GEMINI],
        config=types.GenerateContentConfig(temperature=0),
    )
    return Transcription(texte=(r.text or "").strip(), modele=modele)


@lru_cache
def _whisper_local(modele: str):
    """Modèle faster-whisper chargé une seule fois (CPU, int8)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise STTNonConfigure("STT_FOURNISSEUR=local : installez faster-whisper (pip install faster-whisper).") from e
    return WhisperModel(modele, device="cpu", compute_type="int8")
