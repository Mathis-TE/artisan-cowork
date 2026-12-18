"""Photo -> texte : un modèle Qwen qui lit les images sur Groq (GROQ_API_KEY, la même clé que le copilote)."""
import base64
import os
import re
from abc import ABC, abstractmethod

from ..socle.erreurs import ServiceIndisponible
from .base import proteger

CONSIGNE = "Recopie fidèlement tout le texte de cette image, ligne par ligne, sans commentaire ni mise en forme."


def url_image(contenu: bytes, mime: str) -> str:
    """Image encodée en data URL base64, le format attendu par l'API de vision de Groq."""
    return f"data:{mime};base64,{base64.b64encode(contenu).decode()}"


class LecteurImage(ABC):
    """Interface de l'OCR : les services (notes, factures) ne connaissent qu'elle. Une sous-classe implémente
    `lire_brut` ; `lire` ajoute la gestion des erreurs et le nettoyage du texte.
    """
    def lire(self, contenu: bytes, mime: str) -> str:
        """Texte de l'image, sans le raisonnement <think> que certains modèles ajoutent."""
        texte = proteger(self.lire_brut, contenu, mime)
        return re.sub(r"<think>.*?</think>", "", texte, flags=re.S).strip()

    @abstractmethod
    def lire_brut(self, contenu: bytes, mime: str) -> str:
        """Appel au fournisseur, sans protection : renvoie le texte brut lu sur l'image."""
        ...


class VisionGroq(LecteurImage):
    """OCR par un modèle de vision Qwen sur Groq. Le modèle se change avec OCR_MODELE_GROQ sans toucher au code."""
    def __init__(self, cle: str, modele: str | None = None):
        self.cle = cle
        self.modele = modele or os.getenv("OCR_MODELE_GROQ", "qwen/qwen3.8-27b")

    def lire_brut(self, contenu: bytes, mime: str) -> str:
        from groq import Groq

        r = Groq(api_key=self.cle).chat.completions.create(model=self.modele, temperature=0, messages=[{
            "role": "user",
            "content": [{"type": "text", "text": CONSIGNE},
                        {"type": "image_url", "image_url": {"url": url_image(contenu, mime)}}],
        }])
        return r.choices[0].message.content or ""


class OcrNonConfigure(LecteurImage):
    """Lecteur utilisé quand GROQ_API_KEY manque : chaque lecture répond 503 avec la marche à suivre."""
    def lire_brut(self, contenu: bytes, mime: str) -> str:
        raise ServiceIndisponible("OCR non configuré : ajoutez GROQ_API_KEY.")


def lecteur_depuis_env() -> LecteurImage:
    """Fabrique : VisionGroq si la clé Groq est présente, sinon OcrNonConfigure."""
    groq = os.getenv("GROQ_API_KEY")
    return VisionGroq(groq) if groq else OcrNonConfigure()
