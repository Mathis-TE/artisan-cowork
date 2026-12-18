"""Erreurs métier, indépendantes de HTTP.

Les services lèvent ces erreurs ; un seul gestionnaire (installé dans main.py) les traduit en réponse HTTP
grâce au code porté par chaque classe. Le message est en français : il est affiché tel quel à Bruno.
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ErreurMetier(Exception):
    """Base de toutes les erreurs prévues. `statut_http` dit comment la présenter à l'API."""

    statut_http = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class Introuvable(ErreurMetier):
    """La ressource demandée n'existe pas (404)."""
    statut_http = 404


class Conflit(ErreurMetier):
    """L'action contredit l'état actuel (devis déjà envoyé, référence existante, contexte TVA incomplet…)."""

    statut_http = 409


class DonneeInvalide(ErreurMetier):
    """La donnée envoyée est cohérente en forme mais refusée par une règle métier (422)."""
    statut_http = 422


class FichierRefuse(ErreurMetier):
    """Fichier déposé vide (400), trop lourd (413) ou d'un format non pris en charge (415)."""

    def __init__(self, message: str, statut_http: int):
        super().__init__(message)
        self.statut_http = statut_http


class ErreurServiceExterne(ErreurMetier):
    """Le fournisseur (OCR, transcription, LLM) a répondu par une erreur."""

    statut_http = 502


class ServiceIndisponible(ErreurMetier):
    """Service non configuré (clé absente) ou injoignable (graphe, LLM)."""

    statut_http = 503


class QuotaAtteint(ErreurMetier):
    """Le fournisseur d'IA limite le nombre d'appels : réessayer plus tard (429)."""
    statut_http = 429


def installer_gestionnaires(app: FastAPI) -> None:
    """Branche sur l'application le gestionnaire unique qui transforme une ErreurMetier en réponse HTTP `{"detail":
    message}`.
    """
    @app.exception_handler(ErreurMetier)
    def erreur_metier(request: Request, exc: ErreurMetier) -> JSONResponse:
        return JSONResponse(status_code=exc.statut_http, content={"detail": exc.message})
