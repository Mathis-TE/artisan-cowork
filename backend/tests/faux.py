"""Faux fournisseurs d'IA pour les tests : ils respectent les mêmes interfaces que les vrais."""
from app.ia.ocr import LecteurImage
from app.ia.transcription import Transcripteur


class LecteurFixe(LecteurImage):
    """Renvoie toujours le même texte (ou lève `erreur`) et note les images reçues."""

    def __init__(self, texte: str = "", erreur: Exception | None = None):
        self.texte = texte
        self.erreur = erreur
        self.vus: list[tuple[bytes, str]] = []

    def lire_brut(self, contenu: bytes, mime: str) -> str:
        self.vus.append((contenu, mime))
        if self.erreur:
            raise self.erreur
        return self.texte


class TranscripteurFixe(Transcripteur):
    def __init__(self, texte: str = "", erreur: Exception | None = None):
        self.texte = texte
        self.erreur = erreur

    def transcrire_brut(self, contenu: bytes, nom: str) -> str:
        if self.erreur:
            raise self.erreur
        return self.texte
