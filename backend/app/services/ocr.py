"""Photo -> texte. Mistral OCR si son compte est actif (MISTRAL_API_KEY), sinon un modèle Qwen
qui lit les images sur Groq (GROQ_API_KEY, la même clé que le copilote)."""
import base64
import logging
import os
import re

from . import ServiceIndisponible

MODELE_OCR = "mistral-ocr-latest"
MODELE_VISION_GROQ = os.getenv("OCR_MODELE_GROQ", "qwen/qwen3.8-27b")
CONSIGNE = "Recopie fidèlement tout le texte de cette image, ligne par ligne, sans commentaire ni mise en forme."

log = logging.getLogger(__name__)


def _url(contenu: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(contenu).decode()}"


def _mistral(contenu: bytes, mime: str, cle: str) -> str:
    from mistralai.client import Mistral

    r = Mistral(api_key=cle).ocr.process(model=MODELE_OCR, document={"type": "image_url", "image_url": _url(contenu, mime)})
    return "\n\n".join(p.markdown.strip() for p in r.pages if p.markdown)


def _groq(contenu: bytes, mime: str, cle: str) -> str:
    from groq import Groq

    r = Groq(api_key=cle).chat.completions.create(model=MODELE_VISION_GROQ, temperature=0, messages=[{
        "role": "user",
        "content": [{"type": "text", "text": CONSIGNE}, {"type": "image_url", "image_url": {"url": _url(contenu, mime)}}],
    }])
    return r.choices[0].message.content or ""


def lire_image(contenu: bytes, mime: str) -> str:
    mistral, groq = os.getenv("MISTRAL_API_KEY"), os.getenv("GROQ_API_KEY")
    if not mistral and not groq:
        raise ServiceIndisponible("OCR non configuré : ajoutez MISTRAL_API_KEY ou GROQ_API_KEY.")
    texte = None
    if mistral:
        try:
            texte = _mistral(contenu, mime, mistral)
        except Exception as e:  # compte sans budget (402), quota… : on tente Groq s'il est configuré
            if not groq:
                raise
            log.warning("Mistral OCR indisponible, bascule sur Groq : %s", e)
    if texte is None:
        texte = _groq(contenu, mime, groq)
    return re.sub(r"<think>.*?</think>", "", texte, flags=re.S).strip()
