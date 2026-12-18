"""Photo -> texte : un modèle Qwen qui lit les images sur Groq (GROQ_API_KEY, la même clé que le copilote)."""
import base64
import os
import re
from abc import ABC, abstractmethod

from ..socle.erreurs import ServiceIndisponible
from .base import proteger

CONSIGNE = "Recopie fidèlement tout le texte de cette image, ligne par ligne, sans commentaire ni mise en forme."


def url_image(contenu: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(contenu).decode()}"


class LecteurImage(ABC):
    def lire(self, contenu: bytes, mime: str) -> str:
        """Texte de l'image, sans le raisonnement <think> que certains modèles ajoutent."""
        texte = proteger(self.lire_brut, contenu, mime)
        return re.sub(r"<think>.*?</think>", "", texte, flags=re.S).strip()

    @abstractmethod
    def lire_brut(self, contenu: bytes, mime: str) -> str:
        ...


class VisionGroq(LecteurImage):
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
    def lire_brut(self, contenu: bytes, mime: str) -> str:
        raise ServiceIndisponible("OCR non configuré : ajoutez GROQ_API_KEY.")


def lecteur_depuis_env() -> LecteurImage:
    groq = os.getenv("GROQ_API_KEY")
    return VisionGroq(groq) if groq else OcrNonConfigure()
