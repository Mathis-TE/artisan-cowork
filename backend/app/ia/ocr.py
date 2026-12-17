"""Photo -> texte. Mistral OCR si son compte est actif (MISTRAL_API_KEY), sinon un modèle Qwen qui lit les images
sur Groq (GROQ_API_KEY, la même clé que le copilote) ; Mistral en panne (402, quota) bascule sur Groq."""
import base64
import logging
import os
import re
from abc import ABC, abstractmethod

from ..socle.erreurs import ServiceIndisponible
from .base import proteger

log = logging.getLogger(__name__)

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


class OcrMistral(LecteurImage):
    MODELE = "mistral-ocr-latest"

    def __init__(self, cle: str):
        self.cle = cle

    def lire_brut(self, contenu: bytes, mime: str) -> str:
        from mistralai.client import Mistral

        r = Mistral(api_key=self.cle).ocr.process(
            model=self.MODELE, document={"type": "image_url", "image_url": url_image(contenu, mime)})
        return "\n\n".join(p.markdown.strip() for p in r.pages if p.markdown)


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


class LecteurAvecRepli(LecteurImage):
    """Essaie le lecteur principal ; à la moindre erreur, le lecteur de secours."""

    def __init__(self, principal: LecteurImage, secours: LecteurImage):
        self.principal = principal
        self.secours = secours

    def lire_brut(self, contenu: bytes, mime: str) -> str:
        try:
            return self.principal.lire_brut(contenu, mime)
        except Exception as e:
            log.warning("%s indisponible, bascule sur %s : %s",
                        type(self.principal).__name__, type(self.secours).__name__, e)
            return self.secours.lire_brut(contenu, mime)


class OcrNonConfigure(LecteurImage):
    def lire_brut(self, contenu: bytes, mime: str) -> str:
        raise ServiceIndisponible("OCR non configuré : ajoutez MISTRAL_API_KEY ou GROQ_API_KEY.")


def lecteur_depuis_env() -> LecteurImage:
    mistral, groq = os.getenv("MISTRAL_API_KEY"), os.getenv("GROQ_API_KEY")
    if mistral and groq:
        return LecteurAvecRepli(OcrMistral(mistral), VisionGroq(groq))
    if mistral:
        return OcrMistral(mistral)
    if groq:
        return VisionGroq(groq)
    return OcrNonConfigure()
