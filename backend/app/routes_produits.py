"""Catalogue modifiable par Bruno. La base fait foi ; le graphe du copilote est resynchronisé dans la même requête.

Si le graphe ne répond pas, la modification est annulée : la base et le graphe ne divergent jamais.
"""
import logging
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response
from neo4j import Driver
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import schemas
from .database import get_db
from .graph.ontologie import FAMILLE_PAR_CATEGORIE
from .graph.accords import synchroniser_accords
from .graph.produits import synchroniser_produits
from .models import Accord, DevisLigne, FactureLigne, Fournisseur, Produit
from .routes_copilote import get_graphe

log = logging.getLogger(__name__)
router = APIRouter()


class ProduitMaj(BaseModel):
    fournisseur: str
    categorie: str
    designation: str = Field(min_length=1)
    dimensions: str = ""
    prix_achat_ht: Decimal = Field(gt=0)
    coef_marge: Decimal = Field(gt=0)
    temps_pose_h: Decimal = Field(ge=0)
    taux_horaire_pose: Decimal = Field(ge=0)
    uw: Decimal | None = Field(default=None, gt=0)
    source: str = ""

    @field_validator("categorie")
    @classmethod
    def categorie_connue(cls, v: str) -> str:
        if v not in FAMILLE_PAR_CATEGORIE:
            raise ValueError(f"Catégorie inconnue : {v}. Choix : {', '.join(FAMILLE_PAR_CATEGORIE)}")
        return v


class ProduitIn(ProduitMaj):
    ref: str

    @field_validator("ref")
    @classmethod
    def ref_propre(cls, v: str) -> str:
        v = v.strip().upper()
        if not v:
            raise ValueError("Référence obligatoire.")
        return v


def produit_out(p: Produit) -> schemas.ProduitOut:
    return schemas.ProduitOut(**{c: getattr(p, c) for c in (
        "ref", "categorie", "designation", "dimensions", "prix_achat_ht", "coef_marge",
        "temps_pose_h", "taux_horaire_pose", "uw", "source")}, fournisseur=p.fournisseur.nom)


def _fournisseur(db: Session, nom: str) -> Fournisseur:
    f = db.scalar(select(Fournisseur).where(Fournisseur.nom == nom))
    if not f:
        raise HTTPException(422, f"Fournisseur inconnu : {nom}")
    return f


def _appliquer(p: Produit, payload: ProduitMaj, f: Fournisseur) -> None:
    p.fournisseur = f
    for champ in ("categorie", "designation", "dimensions", "prix_achat_ht", "coef_marge", "temps_pose_h",
                  "taux_horaire_pose", "uw", "source"):
        setattr(p, champ, getattr(payload, champ))


def _valider(db: Session, driver: Driver, synchroniser=None) -> None:
    """Graphe d'abord, base ensuite : si le graphe échoue, rien n'est enregistré."""
    db.flush()
    try:
        (synchroniser or synchroniser_produits)(driver, db)
    except Exception as e:
        db.rollback()
        log.warning("Synchronisation du graphe impossible : %s", e)
        raise HTTPException(503, "Graphe indisponible : modification annulée, réessayez.") from e
    db.commit()


@router.get("/referentiel/choix", tags=["Référentiel"])
def choix_referentiel(db: Session = Depends(get_db)):
    return {"categories": list(FAMILLE_PAR_CATEGORIE),
            "fournisseurs": list(db.scalars(select(Fournisseur.nom).order_by(Fournisseur.nom)))}


@router.post("/produits", response_model=schemas.ProduitOut, status_code=201, tags=["Référentiel"])
def ajouter_produit(payload: ProduitIn, db: Session = Depends(get_db), driver: Driver = Depends(get_graphe)):
    if db.get(Produit, payload.ref):
        raise HTTPException(409, f"La référence {payload.ref} existe déjà.")
    p = Produit(ref=payload.ref)
    _appliquer(p, payload, _fournisseur(db, payload.fournisseur))
    db.add(p)
    _valider(db, driver)
    return produit_out(p)


@router.put("/produits/{ref}", response_model=schemas.ProduitOut, tags=["Référentiel"])
def modifier_produit(ref: str, payload: ProduitMaj, db: Session = Depends(get_db),
                     driver: Driver = Depends(get_graphe)):
    p = db.get(Produit, ref)
    if not p:
        raise HTTPException(404, f"Produit introuvable : {ref}")
    _appliquer(p, payload, _fournisseur(db, payload.fournisseur))
    _valider(db, driver)
    return produit_out(p)


@router.delete("/produits/{ref}", status_code=204, tags=["Référentiel"])
def supprimer_produit(ref: str, db: Session = Depends(get_db), driver: Driver = Depends(get_graphe)):
    p = db.get(Produit, ref)
    if not p:
        raise HTTPException(404, f"Produit introuvable : {ref}")
    nb_devis = db.scalar(select(func.count()).select_from(DevisLigne).where(DevisLigne.produit_ref == ref))
    nb_factures = db.scalar(select(func.count()).select_from(FactureLigne).where(FactureLigne.produit_ref_canonique == ref))
    if nb_devis or nb_factures:
        raise HTTPException(409, f"{ref} figure dans {nb_devis} ligne(s) de devis et {nb_factures} ligne(s) de facture : "
                                 "modifiez-le plutôt que de le supprimer.")
    db.delete(p)
    _valider(db, driver)
    return Response(status_code=204)


# ---------- Accords fournisseurs (renégociation) ----------
class AccordIn(BaseModel):
    accord_actif: bool
    remise_pct: float = Field(ge=0, le=100)
    date_fin: date | None = None
    note: str | None = ""


@router.put("/accords/{id}", tags=["Référentiel"])
def modifier_accord(id: int, payload: AccordIn, db: Session = Depends(get_db), driver: Driver = Depends(get_graphe)):
    a = db.get(Accord, id)
    if not a:
        raise HTTPException(404, f"Accord introuvable : {id}")
    a.accord_actif, a.remise_pct, a.date_fin = payload.accord_actif, payload.remise_pct, payload.date_fin
    a.note = (payload.note or "").strip() or None
    _valider(db, driver, lambda drv, s: synchroniser_accords(drv, s))
    return {"id": a.id, "fournisseur": a.fournisseur.nom, "accord_actif": a.accord_actif, "remise_pct": a.remise_pct,
            "date_fin": a.date_fin, "note": a.note}
