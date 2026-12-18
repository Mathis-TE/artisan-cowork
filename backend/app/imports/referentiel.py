"""Charge le référentiel de Bruno (xlsx) dans la base SQL. Idempotent : ne fait rien si la base est déjà remplie."""
import os
import re
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Accord, Fournisseur, Produit, Regle

REPO_ROOT = Path(__file__).resolve().parents[3]


def chemin_referentiel() -> Path:
    """Chemin du référentiel Excel : REFERENTIEL_PATH, sinon data/ puis sujet/ à la racine du dépôt."""
    if os.getenv("REFERENTIEL_PATH"):
        return Path(os.environ["REFERENTIEL_PATH"])
    for p in [
        REPO_ROOT / "data" / "2-Referentiels-Ateliers-Michel (1).xlsx",
        REPO_ROOT / "sujet" / "2-Referentiels-Ateliers-Michel.xlsx",
    ]:
        if p.exists():
            return p
    raise FileNotFoundError("Référentiel Excel introuvable (définissez REFERENTIEL_PATH).")


def nombre_fr(valeur) -> float | None:
    """'1 450,00 €' -> 1450.0 ; '2,5 h' -> 2.5 ; '5,5%' -> 5.5 ; '1,30' -> 1.3."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    s = re.sub(r"[^0-9,.\-]", "", str(valeur).replace("\u202f", "").replace("\xa0", ""))
    if not s:
        return None
    return float(s.replace(",", "."))


def nom_fournisseur(brut: str) -> tuple[str, bool]:
    """« Atelier (Fabrication) » -> (« Atelier », True) : la mention signale la fabrication interne."""
    interne = "fabrication" in brut.lower()
    return re.sub(r"\s*\(Fabrication\)", "", brut).strip(), interne


def _fournisseur(db: Session, brut: str) -> Fournisseur:
    """Le fournisseur de ce nom, créé s'il n'existe pas encore."""
    nom, interne = nom_fournisseur(brut)
    f = db.scalar(select(Fournisseur).where(Fournisseur.nom == nom))
    if not f:
        f = Fournisseur(nom=nom, interne=interne)
        db.add(f)
        db.flush()
    return f


def seed_referentiel(db: Session, chemin: Path | None = None) -> bool:
    """Importe les trois onglets du référentiel (tarifs, règles RGE, accords fournisseurs). Renvoie False si la base
    était déjà remplie.
    """
    if db.scalar(select(Produit.ref).limit(1)):
        return False
    wb = load_workbook(chemin or chemin_referentiel(), read_only=True, data_only=True)

    for r in list(wb["Grille_Tarifs_Fournisseurs"].iter_rows(values_only=True))[1:]:
        if not r[0]:
            continue
        f = _fournisseur(db, r[2])
        db.add(Produit(
            ref=r[0], fournisseur_id=f.id, categorie=r[1], designation=r[3],
            dimensions=str(r[4]).replace(" x ", " × ").replace(" cm", ""),
            prix_achat_ht=nombre_fr(r[5]), coef_marge=nombre_fr(r[6]),
            temps_pose_h=nombre_fr(r[8]), taux_horaire_pose=nombre_fr(r[9]),
            uw=nombre_fr(r[10]), source=r[11] or "",
        ))

    for r in list(wb["Regles_RGE_2026"].iter_rows(values_only=True))[1:]:
        if not r[0]:
            continue
        db.add(Regle(
            code=r[0], categorie=r[1], condition=r[2], seuil_technique=r[3] or "",
            taux_tva=nombre_fr(r[4]), majoration_pose_pct=nombre_fr(r[5]) or 0,
            mention_obligatoire=r[6] or "", source_reglementaire=r[7] or "",
        ))

    for r in list(wb["Accords_Fournisseurs"].iter_rows(values_only=True))[1:]:
        if not r[0]:
            continue
        f = _fournisseur(db, r[0])
        fin = r[3] if isinstance(r[3], date) else (date.fromisoformat(str(r[3])[:10]) if r[3] else None)
        db.add(Accord(
            fournisseur_id=f.id, accord_actif=str(r[1]).strip().lower() == "oui",
            remise_pct=nombre_fr(r[2]) or 0, date_fin=fin, note=r[4],
        ))
    db.commit()
    return True
