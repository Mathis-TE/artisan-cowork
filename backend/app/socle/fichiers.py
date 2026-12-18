"""Fichiers déposés par Bruno (photos de notes, mémos vocaux, scans de factures), gardés à côté de la base."""
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from .erreurs import FichierRefuse

IMAGES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
AUDIOS = {"audio/webm": ".webm", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/mpeg": ".mp3",
          "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/ogg": ".ogg"}


@dataclass(frozen=True)
class FichierRecu:
    """Un fichier accepté : son contenu, son type MIME et le nom sous lequel il est conservé."""
    contenu: bytes
    mime: str
    nom: str  # nom sous lequel l'original est conservé


class StockageFichiers:
    """Reçoit, contrôle et conserve les fichiers déposés. Les originaux sont gardés pour pouvoir relire une note ou
    une facture plus tard.
    """
    def __init__(self, dossier: Path):
        self.dossier = dossier

    @classmethod
    def depuis_env(cls) -> "StockageFichiers":
        """Volume Docker backend-data par défaut ; UPLOADS_DIR pour un autre dossier."""
        return cls(Path(os.getenv("UPLOADS_DIR") or "/app/data/uploads"))

    async def recevoir(self, fichier: UploadFile, formats: dict[str, str], max_mo: int) -> FichierRecu:
        """Contrôle le format et la taille, puis conserve l'original sous un nom unique."""
        mime = (fichier.content_type or "").split(";")[0].strip().lower()
        if mime not in formats:
            raise FichierRefuse(f"Format non pris en charge : {mime or 'inconnu'}.", 415)
        contenu = await fichier.read()
        if len(contenu) > max_mo * 1024 * 1024:
            raise FichierRefuse(f"Fichier trop lourd (maximum {max_mo} Mo).", 413)
        if not contenu:
            raise FichierRefuse("Fichier vide.", 400)
        nom = f"{uuid.uuid4().hex[:12]}{formats[mime]}"
        self.dossier.mkdir(parents=True, exist_ok=True)
        (self.dossier / nom).write_bytes(contenu)
        return FichierRecu(contenu, mime, nom)
