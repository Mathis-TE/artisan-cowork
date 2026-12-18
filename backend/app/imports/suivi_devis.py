"""Import unique du tableur « SUIVI DEVIS 2026 » de Bruno : ensuite, les devis se suivent dans la plateforme.

Règles de nettoyage reprises de scripts/generer_donnees_demo.py (numéros « D2 » ou « 2026/7 », dates sans année
= 2026, montants « 8 330€ », statut « ok » = signé). Un devis importé n'a pas de lignes : seul son montant est connu.
Statut vide dans le suivi : « en attente » (devis émis dont on ignore la réponse), signalé dans la remarque.
"""
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Devis

ORIGINE = "suivi_excel"


def numero_canonique(v) -> str:
    """« D7 » ou « 2026/7 » -> « D2026-007 », le format des devis de la plateforme."""
    s = str(v).strip()
    if m := re.fullmatch(r"D(\d+)", s):
        return f"D2026-{int(m[1]):03d}"
    if m := re.fullmatch(r"2026/(\d+)", s):
        return f"D2026-{int(m[1]):03d}"
    return s


def date_suivi(v) -> date | None:
    """Date du suivi ; « 15/03 » sans année est lu en 2026."""
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})", s):
        return date(2026, int(m[2]), int(m[1]))
    return None


def montant(v) -> float | None:
    """« 8 330€ » -> 8330.0, None si la case est vide."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^0-9,.\-]", "", str(v)).replace(",", ".")
    return float(s) if s else None


def statut_suivi(v) -> tuple[str, int]:
    """(statut, relances indiquées dans le statut)."""
    s = str(v or "").strip().lower()
    if not s or s == "none":
        return "en_attente", 0
    if s.startswith("sign") or s == "ok":
        return "signe", 0
    if s.startswith("envoy"):
        return "envoye", 0
    if s.startswith("relanc"):
        m = re.search(r"(\d+)", s)
        return "relance", int(m[1]) if m else 1
    if "refaire" in s:
        return "brouillon", 0
    if s in ("perdu", "refuse", "refusé"):
        return "refuse", 0
    return "en_attente", 0


def relances(v) -> int:
    """Nombre de relances de la colonne dédiée : un chiffre, ou 1 pour « x » ou « oui »."""
    s = str(v or "").strip().lower()
    if not s:
        return 0
    return int(s) if s.isdigit() else 1  # « x », « oui »


def tva_suivi(v) -> float | None:
    """Taux de TVA reconnu dans la case (5,5, 10 ou 20), None sinon."""
    s = str(v or "").replace(",", ".").strip()
    for t in (5.5, 10.0, 20.0):
        if re.match(rf"^{t:g}\b", s):
            return t
    return None


def nom_client(v) -> str:
    """« MME PASQUIER » -> « Mme Pasquier »."""
    s = str(v or "").strip()
    if s.isupper():  # « MME PASQUIER » -> « Mme Pasquier »
        s = " ".join(w if w == "M." else w.capitalize() for w in s.split())
    return s


def importer_suivi_devis(db: Session, chemin: Path) -> dict[str, int]:
    """Importe les devis du suivi absents de la base. Sans effet la seconde fois."""
    from openpyxl import load_workbook

    ws = load_workbook(chemin, read_only=True, data_only=True).worksheets[0]
    existants = set(db.scalars(select(Devis.numero)))
    importes = ignores = 0
    for r in ws.iter_rows(min_row=3, values_only=True):
        if not r or not r[0]:
            continue
        num, d, client, ville, objet, ht, tva, statut, relance, remarque = (list(r) + [None] * 10)[:10]
        numero, jour, total = numero_canonique(num), date_suivi(d), montant(ht)
        if numero in existants or jour is None or total is None or not client:
            ignores += 1
            continue
        st, nb = statut_suivi(statut)
        taux = tva_suivi(tva)
        notes = [str(remarque).strip()] if remarque else []
        if not str(statut or "").strip():
            notes.append("statut absent du suivi")
        if taux is None:
            notes.append(f"TVA du suivi : {tva or 'vide'}")
        db.add(Devis(numero=numero, date_emission=jour, client=nom_client(client), ville=str(ville or "").strip(),
                     objet=str(objet or "").strip(), statut=st, nb_relances=nb or relances(relance),
                     total_ht=Decimal(str(total)),
                     total_ttc=Decimal(str(round(total * (1 + (taux or 0) / 100), 2))),
                     valide_par_bruno=True, origine=ORIGINE, remarque=" · ".join(notes)))
        existants.add(numero)
        importes += 1
    db.commit()
    return {"importes": importes, "ignores": ignores}
