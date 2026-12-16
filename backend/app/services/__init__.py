"""Services externes (OCR, transcription) et fichiers déposés par Bruno."""
import os
from pathlib import Path


class ServiceIndisponible(RuntimeError):
    """Service externe non configuré (clé absente) : message en français, affiché tel quel à Bruno."""


def dossier_uploads() -> Path:
    """Photos et vocaux d'origine, gardés à côté de la base (volume Docker backend-data)."""
    base = os.getenv("UPLOADS_DIR") or "/app/data/uploads"
    dossier = Path(base)
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier
