"""Imports des fichiers de Bruno : export comptable du cabinet (CSV) et planning des poses (Excel).

Repris de la branche de Daryl (feature/integration-llm-huggingface), sans les parties notes et factures.
"""
import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Devis, MouvementComptable, PlanningPose
from .suivi_devis import ORIGINE as ORIGINE_SUIVI
from .suivi_devis import importer_suivi_devis

# Distributeurs qui facturent Bruno sans être des fournisseurs du référentiel : nom canonique -> écritures vues.
FOURNISSEURS_EXTERNES: dict[str, list[str]] = {
    "KPRO Menuiseries": ["KPRO", "KPRO MENUISERIES", "K-PRO"],
    "Menuiz'Ouest": ["MENUIZ'OUEST", "MENUIZ OUEST", "MENUIZOUEST"],
    "FenêtrAlu SAS": ["FENETRALU", "FENETRALU SAS", "FENÊTRALU", "FENÊTRALU SAS"],
}


def normaliser_fournisseur_externe(nom_brut: str | None) -> str:
    """Nom canonique d'un distributeur à partir du libellé de l'écriture (« K-PRO fact. » -> « KPRO Menuiseries »)."""
    if not nom_brut:
        return "Fournisseur inconnu"
    cle = nom_brut.strip().upper()
    for canonique, alias in FOURNISSEURS_EXTERNES.items():
        if cle == canonique.upper() or any(a.upper() in cle for a in alias):
            return canonique
    return nom_brut.strip()


def nombre(v: Any) -> float | None:
    """Montant écrit à la française (« 1 450,00 € ») -> float, None si illisible."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^0-9,.\-]", "", str(v).replace(" ", "").replace("\xa0", "")).replace(",", ".")
    if not s or s in ("-", "."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def date_fr(v: Any) -> date | None:
    """Date de l'export ou du tableur, quel que soit son format (20260115, 2026-01-15, 15/01/2026…), None si
    illisible.
    """
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if not v:
        return None
    s = str(v).strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _nom_client(v: str) -> str:
    """« MME PASQUIER » -> « Mme Pasquier » ; laisse les noms déjà en casse normale."""
    s = (v or "").strip()
    if s.isupper():
        s = " ".join(w.capitalize() if w not in ("M.", "SCI") else w for w in s.split())
    return s


def _tiers(journal: str, libelle: str) -> str:
    """Client (journal VE) ou fournisseur (journal AC) déduit du libellé de l'écriture."""
    s = (libelle or "").strip()
    if journal == "VE":
        return _nom_client(re.sub(r"^Fact\.?\s+", "", s, flags=re.IGNORECASE).strip())
    if journal == "AC":
        return normaliser_fournisseur_externe(re.sub(r"\s+(avoir|fact\.?)$", "", s, flags=re.IGNORECASE).strip())
    return s


def parser_csv_compta(contenu: bytes) -> list[dict[str, Any]]:
    """Export du cabinet : latin-1 ou utf-8, séparateur ';', décimales ','. Lignes « # » ignorées."""
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = contenu.decode("latin-1")
    utiles = [l for l in texte.splitlines() if l.strip() and not l.strip().startswith("#")]
    resultats = []
    for row in csv.DictReader(io.StringIO("\n".join(utiles)), delimiter=";"):
        journal = (row.get("JournalCode") or "").strip().upper()
        dt = date_fr(row.get("EcritureDate"))
        if not journal or dt is None:
            continue
        debit, credit = nombre(row.get("Debit")) or 0.0, nombre(row.get("Credit")) or 0.0
        libelle = (row.get("EcritureLib") or "").strip()
        if journal == "VE":  # ventes : taux moyen rénovation, l'export du cabinet ne ventile pas la TVA
            sens, ht, taux = "entree", round(credit or debit, 2), 10.0
        elif journal == "BQ":
            sens, ht, taux = ("entree", round(debit, 2), 0.0) if debit > 0 else ("sortie", round(credit, 2), 0.0)
        elif journal == "AC":
            sens, ht, taux = "sortie", round(debit or credit, 2), 20.0
        else:
            sens, ht, taux = ("entree" if credit >= debit else "sortie"), round(max(debit, credit), 2), 0.0
        if ht == 0:
            continue
        tva = round(ht * taux / 100, 2)
        resultats.append({"sens": sens, "journal": journal, "date_operation": dt, "libelle": libelle,
                          "client_ou_tiers": _tiers(journal, libelle), "piece_ref": (row.get("PieceRef") or "").strip(),
                          "montant_ht": ht, "taux_tva": taux, "montant_tva": tva, "montant_ttc": round(ht + tva, 2)})
    return resultats


def importer_csv_compta(db: Session, contenu: bytes, source: str = "export_csv") -> dict[str, Any]:
    """Importe les écritures, en ignorant celles déjà présentes (même journal, date, pièce, libellé, montant)."""
    cle = lambda m: (m["journal"], m["date_operation"], m["piece_ref"], m["libelle"], round(float(m["montant_ht"]), 2))  # noqa: E731
    importees = doublons = 0
    items = parser_csv_compta(contenu)
    # Une facture passée en compta depuis son scan est remplacée par l'écriture du cabinet, qui fait foi.
    pieces_achats = {i["piece_ref"].upper() for i in items if i["journal"] == "AC" and i["piece_ref"]}
    for m in db.scalars(select(MouvementComptable).where(MouvementComptable.source_import == "scan")):
        if m.piece_ref.strip().upper() in pieces_achats:
            db.delete(m)
    db.flush()
    existants = {cle(vars(m)) for m in db.scalars(select(MouvementComptable))}
    for item in items:
        if cle(item) in existants:
            doublons += 1
            continue
        existants.add(cle(item))
        db.add(MouvementComptable(**{**item, "montant_ht": Decimal(str(item["montant_ht"])),
                                     "montant_tva": Decimal(str(item["montant_tva"])),
                                     "montant_ttc": Decimal(str(item["montant_ttc"]))}, source_import=source))
        importees += 1
    db.commit()
    tous = list(db.scalars(select(MouvementComptable)))
    somme = lambda f: round(sum(float(m.montant_ht) for m in tous if f(m)), 2)  # noqa: E731
    return {"lignes_importees": importees, "doublons_ignores": doublons,
            "total_facture_ht": somme(lambda m: m.journal == "VE"),
            "total_encaisse_ht": somme(lambda m: m.journal == "BQ" and m.sens == "entree"),
            "total_achats_ht": somme(lambda m: m.journal == "AC")}


def _seed_planning(db: Session, fichier: Path) -> int:
    """Importe le planning des poses (Excel) si la table est vide. Renvoie le nombre de poses ajoutées."""
    if db.scalar(select(PlanningPose.id).limit(1)) or not fichier.exists():
        return 0
    from openpyxl import load_workbook

    ajoutes = 0
    for r in load_workbook(fichier, read_only=True, data_only=True).worksheets[0].iter_rows(min_row=3, values_only=True):
        if not r or not r[0]:
            continue
        sem, jour, equipe, client, adresse, ouvrage, prev, reel, note = (list(r) + [None] * 9)[:9]
        db.add(PlanningPose(semaine=str(sem or "").strip(), jour=str(jour or "").strip(), equipe=str(equipe or "").strip(),
                            client_nom=_nom_client(str(client or "")), adresse=str(adresse or "").strip(),
                            ouvrage=str(ouvrage or "").strip(), heures_prevues=Decimal(str(nombre(prev) or 0)),
                            heures_reelles=Decimal(str(nombre(reel))) if nombre(reel) is not None else None,
                            note_incident=str(note or "").strip()))
        ajoutes += 1
    db.commit()
    return ajoutes


def seed_metier(db: Session, dossier_data: Path | None) -> dict[str, int]:
    """Charge l'export comptable, le planning et l'historique des devis de data/ au premier démarrage (idempotent).
    Ensuite, tout se tient dans la plateforme : ces fichiers ne sont plus relus."""
    stats = {"mouvements_comptables": 0, "poses": 0, "devis_historiques": 0}
    if dossier_data is None or not dossier_data.is_dir():
        return stats
    if not db.scalar(select(MouvementComptable.id).limit(1)):
        for csv_path in sorted((dossier_data / "02-Comptabilite").glob("*.csv")):
            stats["mouvements_comptables"] += importer_csv_compta(db, csv_path.read_bytes(), csv_path.name)["lignes_importees"]
    stats["poses"] = _seed_planning(db, dossier_data / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx")
    suivi = next((dossier_data / "01-Tableurs-de-Bruno").glob("SUIVI DEVIS*.xlsx"), None)
    if suivi and not db.scalar(select(Devis.id).where(Devis.origine == ORIGINE_SUIVI).limit(1)):
        stats["devis_historiques"] = importer_suivi_devis(db, suivi)["importes"]
    return stats
