"""Connexion et déconnexion de Bruno (voir socle/authentification.py)."""
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from ... import schemas
from ...socle.authentification import (DUREE_SESSION_S, NOM_COOKIE, cookie_securise, creer_jeton,
                                       identifiants_valides, lire_jeton, protection_active, utilisateur_attendu)

router = APIRouter(prefix="/auth", tags=["Connexion"])

TROP_DE_TENTATIVES = "Trop de tentatives : réessayez dans quelques minutes."
IDENTIFIANTS_FAUX = "Identifiant ou mot de passe incorrect."


def adresse_client(request) -> str:
    """Adresse réelle du client, pour le limiteur de tentatives.

    En ligne, X-Forwarded-For vaut « ce que le client a écrit…, IP réelle, IP du proxy Railway » : Railway ajoute l'IP
    réelle, puis nginx ajoute celle de Railway. Le début de la liste est choisi par le client (falsifiable) ; seule
    l'avant-dernière adresse est fiable. En local, nginx seul n'en ajoute qu'une : on la prend."""
    adresses = [a.strip() for a in request.headers.get("x-forwarded-for", "").split(",") if a.strip()]
    if len(adresses) >= 2:
        return adresses[-2]
    if adresses:
        return adresses[0]
    return request.client.host if request.client else "inconnue"


@router.get("/session", response_model=schemas.SessionOut)
def session(request: Request):
    """État de la session, lu par le front au chargement : connecté ou non, et si une protection est active."""
    if not protection_active():
        return schemas.SessionOut(connecte=True, utilisateur=None, protection=False)
    utilisateur = lire_jeton(request.cookies.get(NOM_COOKIE))
    return schemas.SessionOut(connecte=utilisateur is not None, utilisateur=utilisateur, protection=True)


@router.post("/connexion", status_code=204, responses={401: {}, 429: {}})
def connexion(entree: schemas.ConnexionIn, request: Request):
    """Vérifie les identifiants et pose le cookie de session. Après trop d'échecs, l'adresse est bloquée un moment
    (429).
    """
    limiteur = request.app.state.limiteur
    ip = adresse_client(request)
    if limiteur.bloque(ip):
        return JSONResponse(status_code=429, content={"detail": TROP_DE_TENTATIVES})
    if not identifiants_valides(entree.utilisateur, entree.mot_de_passe):
        limiteur.echec(ip)
        return JSONResponse(status_code=401, content={"detail": IDENTIFIANTS_FAUX})
    limiteur.reussite(ip)
    reponse = Response(status_code=204)
    reponse.set_cookie(NOM_COOKIE, creer_jeton(utilisateur_attendu()), max_age=DUREE_SESSION_S, path="/",
                       httponly=True, samesite="lax", secure=cookie_securise())
    return reponse


@router.post("/deconnexion", status_code=204)
def deconnexion():
    """Efface le cookie de session du navigateur."""
    reponse = Response(status_code=204)
    reponse.delete_cookie(NOM_COOKIE, path="/", httponly=True, samesite="lax", secure=cookie_securise())
    return reponse
