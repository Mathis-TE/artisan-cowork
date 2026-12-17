"""Ingestion idempotente des fichiers métier (CSV comptable latin-1, Excel suivi/planning, notes, scans)."""
from __future__ import annotations

import csv
import io
import json
import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..copilote.extracteur import (
    FACTURES_SCANS_CONNUS,
    extraire_facture_scan,
    extraire_note_deterministe,
    normaliser_fournisseur_externe,
)
from ..graph.ontologie import FOURNISSEURS_EXTERNES
from ..models import (
    Chantier,
    Client,
    Devis,
    FactureFournisseur,
    FactureLigne,
    Fournisseur,
    MouvementComptable,
    NoteChantier,
    PlanningPose,
    Produit,
)

# Mémoire légère du nombre de doublons filtrés lors de l'import du suivi Excel
_META_INGESTION: dict[str, int] = {"doublons_detectes": 0}


def get_doublons_detectes() -> int:
    return _META_INGESTION.get("doublons_detectes", 0)


def dossier_data() -> Path | None:
    """Résout le dossier data/ (local repo ou /app/repo-data dans Docker)."""
    candidats: list[Path] = []
    if os.getenv("DATA_DIR"):
        candidats.append(Path(os.environ["DATA_DIR"]))
    ici = Path(__file__).resolve()
    if len(ici.parents) > 2:
        candidats.append(ici.parents[2] / "repo-data")
    if len(ici.parents) > 3:
        candidats.append(ici.parents[3] / "data")
    candidats.append(Path("/app/repo-data"))
    for p in candidats:
        if p.exists() and p.is_dir():
            return p
    return None


def dossier_uploads() -> Path:
    """Retourne un répertoire writable pour archiver les fichiers uploadés (CSV, notes, scans)."""
    env_dir = os.getenv("UPLOADS_DIR")
    if env_dir:
        p = Path(env_dir)
    else:
        p = Path(__file__).resolve().parents[2] / "data" / "uploads"
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        p = Path("/tmp/artisan-cowork-uploads")
        p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------------------
# Utilitaires de normalisation (repris de scripts/generer_donnees_demo.py)
# ---------------------------------------------------------------------------

def _nombre(v: Any) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^0-9,.\-]", "", str(v).replace("\u202f", "").replace("\xa0", "")).replace(",", ".")
    if not s or s in ("-", "."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _date_suivi(v: Any) -> date | None:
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
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", s)
    if m:
        try:
            return date(2026, int(m[2]), int(m[1]))
        except ValueError:
            return None
    return None


def _statut_suivi(v: Any) -> tuple[str, int | None]:
    s = str(v or "").strip().lower()
    if not s:
        return "en_attente", None
    if s.startswith("sign") or s == "ok":
        return "signe", None
    if s.startswith("envoy"):
        return "envoye", None
    if s.startswith("relanc"):
        m = re.search(r"(\d+)", s)
        return "relance", int(m[1]) if m else 1
    if s == "en attente":
        return "en_attente", None
    if "refaire" in s:
        return "brouillon", None
    if s in ("perdu", "refuse", "refusé"):
        return "refuse", None
    return "en_attente", None


def _relances(v: Any) -> int:
    s = str(v or "").strip().lower()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    return 1


def _tva_suivi(v: Any) -> float | None:
    s = str(v or "").replace(",", ".").strip()
    for t in (5.5, 10.0, 20.0):
        if re.match(rf"^{t:g}\b", s):
            return t
    return None


def _nom_client(v: str) -> str:
    s = (v or "").strip()
    if s.isupper():
        s = " ".join(w.capitalize() if w not in ("M.", "SCI") else w for w in s.split())
        s = s.replace("Bertrand-lemoine", "Bertrand-Lemoine")
    return s


def _type_client_depuis_nom(nom: str) -> str:
    bas = nom.lower()
    if "sci " in bas or "copro" in bas or "syndic" in bas:
        return "sci"
    if "mairie" in bas or "commune" in bas or "école" in bas or "ecole" in bas:
        return "collectivite"
    return "particulier"


def _numero_canonique(v: Any) -> str:
    s = str(v).strip()
    m = re.fullmatch(r"D(\d+)", s)
    if m:
        return f"D2026-{int(m[1]):03d}"
    m = re.fullmatch(r"2026/(\d+)", s)
    if m:
        return f"D2026-{int(m[1]):03d}"
    return s


# ---------------------------------------------------------------------------
# 1. Parsing & import CSV comptable (latin-1 / utf-8-sig, ';', décimales ',')
# ---------------------------------------------------------------------------

def _decoder_csv_bytes(contenu_bytes: bytes) -> str:
    try:
        return contenu_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenu_bytes.decode("latin-1")


def _tiers_depuis_ecriture(journal: str, libelle: str) -> str:
    s = (libelle or "").strip()
    if journal == "VE":
        s = re.sub(r"^Fact\.?\s+", "", s, flags=re.IGNORECASE).strip()
        return _nom_client(s)
    if journal == "AC":
        s_net = re.sub(r"\s+(avoir|fact\.?)$", "", s, flags=re.IGNORECASE).strip()
        return normaliser_fournisseur_externe(s_net)
    return s


def parser_csv_compta(contenu_bytes: bytes) -> list[dict[str, Any]]:
    """Parse un export CSV comptable cabinet (latin-1 ou utf-8-sig, séparateur ';', décimales ',')."""
    texte = _decoder_csv_bytes(contenu_bytes)
    lignes_utiles = [
        l for l in texte.splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    if not lignes_utiles:
        return []

    lecteur = csv.DictReader(io.StringIO("\n".join(lignes_utiles)), delimiter=";")
    resultats: list[dict[str, Any]] = []
    for row in lecteur:
        journal = (row.get("JournalCode") or row.get("journal") or "").strip().upper()
        if not journal:
            continue
        dt = _date_suivi(row.get("EcritureDate") or row.get("date"))
        if dt is None:
            continue

        debit = _nombre(row.get("Debit")) or 0.0
        credit = _nombre(row.get("Credit")) or 0.0
        piece_ref = (row.get("PieceRef") or "").strip()
        libelle = (row.get("EcritureLib") or row.get("libelle") or "").strip()
        tiers = _tiers_depuis_ecriture(journal, libelle)

        if journal == "VE":
            sens = "entree"
            montant_ht = round(credit if credit > 0 else debit, 2)
            taux_tva = 10.0  # taux moyen rénovation par défaut si non ventilé dans l'export cabinet
            montant_tva = round(montant_ht * taux_tva / 100.0, 2)
            montant_ttc = round(montant_ht + montant_tva, 2)
        elif journal == "BQ":
            if debit > 0:
                sens = "entree"
                montant_ht = round(debit, 2)
            else:
                sens = "sortie"
                montant_ht = round(credit, 2)
            taux_tva = 0.0
            montant_tva = 0.0
            montant_ttc = montant_ht
        elif journal == "AC":
            sens = "sortie"
            montant_ht = round(debit if debit > 0 else credit, 2)
            taux_tva = 20.0
            montant_tva = round(montant_ht * 0.20, 2)
            montant_ttc = round(montant_ht + montant_tva, 2)
        else:
            sens = "entree" if credit >= debit else "sortie"
            montant_ht = round(max(debit, credit), 2)
            taux_tva = 0.0
            montant_tva = 0.0
            montant_ttc = montant_ht

        if montant_ht == 0:
            continue

        resultats.append({
            "sens": sens,
            "journal": journal,
            "date_operation": dt,
            "libelle": libelle,
            "client_ou_tiers": tiers,
            "piece_ref": piece_ref,
            "montant_ht": montant_ht,
            "taux_tva": taux_tva,
            "montant_tva": montant_tva,
            "montant_ttc": montant_ttc,
        })
    return resultats


def importer_csv_compta(db: Session, contenu_bytes: bytes, source_nom: str = "export_csv") -> dict[str, Any]:
    """Importe les mouvements comptables d'un CSV avec dédoublonnage propre."""
    lignes = parser_csv_compta(contenu_bytes)
    existants = {
        (m.journal, m.date_operation, m.piece_ref, m.libelle, round(float(m.montant_ht), 2))
        for m in db.scalars(select(MouvementComptable))
    }
    devis_par_client = {
        d.client.lower(): d
        for d in db.scalars(select(Devis))
    }
    factures_par_num = {
        f.numero_facture.upper(): f.id
        for f in db.scalars(select(FactureFournisseur))
    }

    importees = 0
    doublons = 0
    for item in lignes:
        cle = (
            item["journal"],
            item["date_operation"],
            item["piece_ref"],
            item["libelle"],
            round(float(item["montant_ht"]), 2),
        )
        if cle in existants:
            doublons += 1
            continue
        existants.add(cle)

        devis_id = None
        taux_tva = item["taux_tva"]
        montant_tva = item["montant_tva"]
        montant_ttc = item["montant_ttc"]

        if item["journal"] == "VE":
            d = devis_par_client.get(item["client_ou_tiers"].lower())
            if d:
                devis_id = d.id
                if d.taux_tva_resume is not None:
                    taux_tva = float(d.taux_tva_resume)
                    montant_tva = round(item["montant_ht"] * taux_tva / 100.0, 2)
                    montant_ttc = round(item["montant_ht"] + montant_tva, 2)

        facture_id = None
        if item["journal"] == "AC" and item["piece_ref"]:
            facture_id = factures_par_num.get(item["piece_ref"].upper())

        db.add(MouvementComptable(
            sens=item["sens"],
            journal=item["journal"],
            date_operation=item["date_operation"],
            libelle=item["libelle"],
            client_ou_tiers=item["client_ou_tiers"],
            piece_ref=item["piece_ref"],
            montant_ht=Decimal(str(item["montant_ht"])),
            taux_tva=taux_tva,
            montant_tva=Decimal(str(montant_tva)),
            montant_ttc=Decimal(str(montant_ttc)),
            devis_id=devis_id,
            facture_fournisseur_id=facture_id,
            source_import=source_nom,
        ))
        importees += 1

    db.commit()

    # Recalcul des totaux consolidés depuis la base
    tous = list(db.scalars(select(MouvementComptable)))
    total_facture_ht = round(sum(float(m.montant_ht) for m in tous if m.journal == "VE"), 2)
    total_encaisse_ht = round(sum(float(m.montant_ht) for m in tous if m.journal == "BQ" and m.sens == "entree"), 2)
    total_achats_ht = round(sum(float(m.montant_ht) for m in tous if m.journal == "AC"), 2)
    return {
        "lignes_importees": importees,
        "doublons_ignores": doublons,
        "total_facture_ht": total_facture_ht,
        "total_encaisse_ht": total_encaisse_ht,
        "total_achats_ht": total_achats_ht,
    }


# ---------------------------------------------------------------------------
# 2. Seed métier idempotent (lancé au lifespan FastAPI, jamais dans seed_referentiel)
# ---------------------------------------------------------------------------

def _get_or_create_client_et_chantier(
    db: Session,
    nom: str,
    ville: str = "",
    adresse: str = "",
    annee_construction: int | None = None,
    est_local_pro: bool = False,
    etage: int = 0,
    sans_ascenseur: bool = False,
    acces_difficile: bool = False,
    zone_abf: bool = False,
) -> tuple[Client, Chantier]:
    nom_propre = _nom_client(nom) or "Client inconnu"
    client = db.scalar(select(Client).where(Client.nom == nom_propre))
    if not client:
        client = Client(nom=nom_propre, type_client=_type_client_depuis_nom(nom_propre))
        db.add(client)
        db.flush()

    chantier = db.scalar(
        select(Chantier).where(Chantier.client_id == client.id, Chantier.ville == (ville or ""))
    )
    if not chantier:
        chantier = Chantier(
            client_id=client.id,
            adresse=adresse or "",
            ville=ville or "",
            annee_construction=annee_construction,
            est_local_pro=est_local_pro,
            etage=etage,
            sans_ascenseur=sans_ascenseur,
            acces_difficile=acces_difficile,
            zone_abf=zone_abf,
        )
        db.add(chantier)
        db.flush()
    else:
        if adresse and not chantier.adresse:
            chantier.adresse = adresse
        if annee_construction and not chantier.annee_construction:
            chantier.annee_construction = annee_construction
        if est_local_pro:
            chantier.est_local_pro = True
        if etage and not chantier.etage:
            chantier.etage = etage
        if sans_ascenseur:
            chantier.sans_ascenseur = True
        if acces_difficile:
            chantier.acces_difficile = True
        if zone_abf:
            chantier.zone_abf = True
    return client, chantier


def _seed_fournisseurs_externes(db: Session) -> int:
    ajoutes = 0
    for nom, aliases in FOURNISSEURS_EXTERNES.items():
        existant = db.scalar(select(Fournisseur).where(Fournisseur.nom == nom))
        if not existant:
            db.add(Fournisseur(nom=nom, interne=False, alias_factures=json.dumps(aliases, ensure_ascii=False)))
            ajoutes += 1
        elif existant.alias_factures == "[]":
            existant.alias_factures = json.dumps(aliases, ensure_ascii=False)
    db.flush()
    return ajoutes


def _seed_notes_chantier(db: Session, data_dir: Path, catalogue: list[dict[str, Any]]) -> int:
    if db.scalar(select(NoteChantier.id).limit(1)):
        return 0
    dossier_notes = data_dir / "05-Notes-de-chantier"
    if not dossier_notes.exists():
        return 0
    nb = 0
    for f in sorted(dossier_notes.glob("note_*.txt")):
        brut = f.read_text(encoding="utf-8")
        entites = extraire_note_deterministe(brut, catalogue)
        _, chantier = _get_or_create_client_et_chantier(
            db,
            nom=entites["client"],
            ville=entites.get("ville", ""),
            annee_construction=entites.get("annee_construction"),
            est_local_pro=bool(entites.get("local_pro")),
            etage=int(entites.get("etage") or 0),
            sans_ascenseur="etage_sans_ascenseur" in entites.get("contraintes", []),
            acces_difficile="etage_sans_ascenseur" in entites.get("contraintes", []),
            zone_abf="hyper_centre_abf" in entites.get("contraintes", []),
        )
        statut = entites["statut_suggere"]
        if f.stem == "note_01" and statut == "a_analyser":
            statut = "pre_devis"
        db.add(NoteChantier(
            chantier_id=chantier.id,
            fichier=f.name,
            client_nom=entites["client"],
            source_type="vocal" if (f.stem == "note_04" or entites["source_type"] == "vocal") else "texte",
            contenu_brut=brut,
            entites_extraites=json.dumps(entites, ensure_ascii=False),
            statut_note=statut,
        ))
        nb += 1
    db.flush()
    return nb


def _seed_devis_historiques(db: Session, data_dir: Path) -> tuple[int, int]:
    if db.scalar(select(Devis.id).limit(1)):
        return 0, _META_INGESTION.get("doublons_detectes", 0)
    fichier = data_dir / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"
    if not fichier.exists():
        return 0, 0

    from openpyxl import load_workbook

    wb = load_workbook(fichier, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    lignes = [r for r in ws.iter_rows(min_row=3, values_only=True) if r and r[0]]
    vus: set[tuple[str, str, Any, Any, str]] = set()
    numeros_pris: set[str] = set()
    doublons = 0
    ajoutes = 0

    for brut in lignes:
        num, d, client, ville, objet, montant, tva, statut, relance, remarque = (list(brut) + [None] * 10)[:10]
        cle = (str(num), str(d), client, objet, str(montant))
        if (str(remarque or "").strip().upper() == "DOUBLON") or cle in vus:
            doublons += 1
            continue
        vus.add(cle)

        numero = _numero_canonique(num)
        if numero in numeros_pris:
            idx = 2
            while f"{numero}-{idx}" in numeros_pris:
                idx += 1
            numero = f"{numero}-{idx}"
        numeros_pris.add(numero)

        st, nb_statut = _statut_suivi(statut)
        nb_rel = nb_statut if nb_statut is not None else _relances(relance)
        dt = _date_suivi(d) or date(2026, 1, 1)
        nom_c = _nom_client(str(client or "Client inconnu"))
        ville_c = str(ville or "").strip()
        montant_ht = round(_nombre(montant) or 0.0, 2)
        tva_val = _tva_suivi(tva)
        taux_effectif = tva_val if tva_val is not None else 20.0
        montant_ttc = round(montant_ht * (1.0 + taux_effectif / 100.0), 2)
        attestation = "a_fournir" if (tva_val is not None and tva_val < 20.0) else "non_applicable"

        _, chantier = _get_or_create_client_et_chantier(db, nom=nom_c, ville=ville_c)

        db.add(Devis(
            numero=numero,
            date_emission=dt,
            client=nom_c,
            ville=ville_c,
            objet=str(objet or "").strip(),
            statut=st,
            nb_relances=nb_rel,
            attestation_tva=attestation,
            total_ht=Decimal(str(montant_ht)),
            total_ttc=Decimal(str(montant_ttc)),
            valide_par_bruno=(st in ("envoye", "en_attente", "relance", "signe", "refuse")),
            chantier_id=chantier.id,
            taux_tva_resume=tva_val,
            source_import="suivi_excel",
        ))
        ajoutes += 1

    _META_INGESTION["doublons_detectes"] = doublons
    db.flush()
    return ajoutes, doublons


def _seed_planning_poses(db: Session, data_dir: Path) -> int:
    if db.scalar(select(PlanningPose.id).limit(1)):
        return 0
    fichier = data_dir / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx"
    if not fichier.exists():
        return 0

    from openpyxl import load_workbook

    wb = load_workbook(fichier, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    devis_par_client = {d.client.lower(): d.id for d in db.scalars(select(Devis))}
    ajoutes = 0
    for r in ws.iter_rows(min_row=3, values_only=True):
        if not r or not r[0]:
            continue
        sem, jour, equipe, client, adresse, ouvrage, prev, reel, note = (list(r) + [None] * 9)[:9]
        nom_c = _nom_client(str(client or ""))
        _get_or_create_client_et_chantier(db, nom=nom_c, adresse=str(adresse or ""))
        db.add(PlanningPose(
            devis_id=devis_par_client.get(nom_c.lower()),
            semaine=str(sem or "").strip(),
            jour=str(jour or "").strip(),
            equipe=str(equipe or "").strip(),
            client_nom=nom_c,
            adresse=str(adresse or "").strip(),
            ouvrage=str(ouvrage or "").strip(),
            heures_prevues=Decimal(str(_nombre(prev) or 0)),
            heures_reelles=Decimal(str(_nombre(reel))) if _nombre(reel) is not None else None,
            note_incident=str(note or "").strip(),
        ))
        ajoutes += 1
    db.flush()
    return ajoutes


def _seed_factures_fournisseurs(db: Session, data_dir: Path, catalogue: list[dict[str, Any]]) -> int:
    if db.scalar(select(FactureFournisseur.id).limit(1)):
        return 0
    dossier_scans = data_dir / "03-Factures-fournisseurs-scannees"
    fichiers_scans = sorted(dossier_scans.glob("*.jpg")) if dossier_scans.exists() else []
    noms = [f.name for f in fichiers_scans] if fichiers_scans else list(FACTURES_SCANS_CONNUS.keys())

    fournisseurs_par_nom = {f.nom.lower(): f for f in db.scalars(select(Fournisseur))}
    produits_par_ref = {p.ref: p for p in db.scalars(select(Produit))}
    ajoutes = 0

    for nom_scan in noms:
        extrait = extraire_facture_scan(nom_scan, None, catalogue, utiliser_llm=False)
        if db.scalar(select(FactureFournisseur.id).where(FactureFournisseur.numero_facture == extrait["numero_facture"])):
            continue
        f_obj = fournisseurs_par_nom.get(extrait["fournisseur"].lower())
        ecarts_pct: list[float] = []
        lignes_orm: list[FactureLigne] = []
        for l in extrait["lignes"]:
            ref_canon = l.get("produit_ref_canonique")
            ecart_ht = None
            if ref_canon and ref_canon in produits_par_ref:
                prix_ref = float(produits_par_ref[ref_canon].prix_achat_ht)
                if prix_ref > 0:
                    ecart_ht = round(float(l["pu_ht_facture"]) - prix_ref, 2)
                    ecarts_pct.append(round((float(l["pu_ht_facture"]) / prix_ref - 1.0) * 100.0, 1))
            lignes_orm.append(FactureLigne(
                ref_fournisseur_brute=l["ref_fournisseur_brute"],
                produit_ref_canonique=ref_canon if (ref_canon in produits_par_ref) else None,
                designation=l["designation"],
                quantite=l["quantite"],
                pu_ht_facture=Decimal(str(l["pu_ht_facture"])),
                ecart_accord_ht=Decimal(str(ecart_ht)) if ecart_ht is not None else None,
            ))
        ecart_max = max(ecarts_pct, key=abs) if ecarts_pct else None
        db.add(FactureFournisseur(
            fournisseur_id=f_obj.id if f_obj else None,
            fournisseur_nom=extrait["fournisseur"],
            numero_facture=extrait["numero_facture"],
            date_facture=_date_suivi(extrait["date_facture"]) or date(2026, 1, 1),
            total_ht=Decimal(str(extrait["total_ht"])),
            tva_20=Decimal(str(extrait["tva_20"])),
            total_ttc=Decimal(str(extrait["total_ttc"])),
            statut_paiement=extrait["statut_paiement"],
            mention_manuscrite=extrait["mention_manuscrite"],
            chemin_scan=nom_scan,
            calcul_juste=bool(extrait["calcul_juste"]),
            ecart_accord_pct=ecart_max,
            lignes=lignes_orm,
        ))
        ajoutes += 1
    db.flush()
    return ajoutes


def seed_donnees_metier(db: Session, data_dir: Path | None = None) -> dict[str, Any]:
    """Charge idempotemment les données métier réelles du dépôt si les tables correspondantes sont vides."""
    racine = data_dir or dossier_data()
    stats: dict[str, Any] = {
        "fournisseurs_externes": _seed_fournisseurs_externes(db),
        "notes": 0,
        "devis_historiques": 0,
        "doublons_detectes": _META_INGESTION.get("doublons_detectes", 0),
        "planning_poses": 0,
        "factures_fournisseurs": 0,
        "mouvements_comptables": 0,
    }
    if racine is None:
        db.commit()
        return stats

    catalogue = [
        {"ref": p.ref, "categorie": p.categorie, "designation": p.designation, "dimensions": p.dimensions}
        for p in db.scalars(select(Produit))
    ]
    stats["notes"] = _seed_notes_chantier(db, racine, catalogue)
    nb_devis, doublons = _seed_devis_historiques(db, racine)
    stats["devis_historiques"] = nb_devis
    stats["doublons_detectes"] = doublons
    stats["planning_poses"] = _seed_planning_poses(db, racine)
    stats["factures_fournisseurs"] = _seed_factures_fournisseurs(db, racine, catalogue)
    db.commit()

    # Comptabilité CSV (idempotent : uniquement si table vide)
    if not db.scalar(select(MouvementComptable.id).limit(1)):
        csv_path = racine / "02-Comptabilite" / "export_compta_2026_cabinet.csv"
        if csv_path.exists():
            res = importer_csv_compta(db, csv_path.read_bytes(), source_nom=csv_path.name)
            stats["mouvements_comptables"] = res["lignes_importees"]

    return stats
