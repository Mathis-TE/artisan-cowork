"""Routes métier (Notes de chantier NER, CRM & Planning, Comptabilité CSV & TVA, OCR Factures fournisseurs)."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from .copilote.extracteur import (
    construire_pre_devis_in,
    extraire_facture_scan,
    extraire_note_chantier,
    normaliser_fournisseur_externe,
)
from .database import get_db
from .engine.alerts import accord_en_vigueur
from .models import (
    Accord,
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
from .services.ingestion import (
    _date_suivi,
    _get_or_create_client_et_chantier,
    dossier_uploads,
    get_doublons_detectes,
    importer_csv_compta,
)

router = APIRouter()

MOIS_FR = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
ORDRE_PIPELINE = ["brouillon", "non_renseigne", "a_refaire", "envoye", "en_attente", "relance", "signe", "perdu"]
TAUX_HORAIRE_MO_REEL = 55.0  # coût horaire main-d'œuvre Atelier Michel (€ HT/h)


def _catalogue_compact(db: Session) -> list[dict[str, Any]]:
    return [
        {
            "ref": p.ref,
            "categorie": p.categorie,
            "designation": p.designation,
            "dimensions": p.dimensions,
            "prix_achat_ht": float(p.prix_achat_ht),
        }
        for p in db.scalars(select(Produit).order_by(Produit.ref))
    ]


def _parser_entites_json(brut: str | None) -> dict[str, Any]:
    if not brut:
        return {}
    try:
        val = json.loads(brut)
        return val if isinstance(val, dict) else {}
    except json.JSONDecodeError:
        return {}


def _serialiser_note(n: NoteChantier) -> dict[str, Any]:
    entites = _parser_entites_json(n.entites_extraites)
    return {
        "id": n.id,
        "chantier_id": n.chantier_id,
        "fichier": n.fichier,
        "client_nom": n.client_nom,
        "source_type": n.source_type,
        "contenu_brut": n.contenu_brut,
        "entites_extraites": entites,
        "pre_devis_propose": construire_pre_devis_in(entites),
        "statut_note": n.statut_note,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


def _compteurs_notes(notes: list[NoteChantier]) -> dict[str, int]:
    compteurs = {"a_analyser": 0, "pre_devis": 0, "valide": 0, "incomplete": 0, "total": len(notes)}
    for n in notes:
        if n.statut_note in compteurs:
            compteurs[n.statut_note] += 1
    return compteurs


# ===========================================================================
# 1. NOTES DE CHANTIER (NER + proposition PreDevisIn)
# ===========================================================================

class NoteChantierCreateIn(BaseModel):
    contenu_brut: str = Field(min_length=1, max_length=20000)
    client_nom: str | None = None
    source_type: str = Field(default="texte", pattern="^(texte|vocal|upload)$")
    fichier: str | None = None
    utiliser_llm: bool = True


@router.get("/notes-chantier", tags=["Notes de chantier"])
def lister_notes_chantier(db: Session = Depends(get_db)):
    notes = list(db.scalars(select(NoteChantier).order_by(NoteChantier.id.desc())))
    return {
        "notes": [_serialiser_note(n) for n in notes],
        "compteurs": _compteurs_notes(notes),
    }


def _creer_note_et_analyser(
    db: Session,
    contenu_brut: str,
    client_nom: str | None = None,
    source_type: str = "texte",
    fichier: str | None = None,
    utiliser_llm: bool = True,
) -> dict[str, Any]:
    catalogue = _catalogue_compact(db)
    entites = extraire_note_chantier(contenu_brut, catalogue, utiliser_llm=utiliser_llm)
    nom_final = (client_nom or "").strip() or entites.get("client") or "Client à identifier"
    entites["client"] = nom_final

    _, chantier = _get_or_create_client_et_chantier(
        db,
        nom=nom_final,
        ville=entites.get("ville") or "",
        annee_construction=entites.get("annee_construction"),
        est_local_pro=bool(entites.get("local_pro")),
        etage=int(entites.get("etage") or 0),
        sans_ascenseur="etage_sans_ascenseur" in (entites.get("contraintes") or []),
        acces_difficile="etage_sans_ascenseur" in (entites.get("contraintes") or []),
        zone_abf="hyper_centre_abf" in (entites.get("contraintes") or []),
    )

    note = NoteChantier(
        chantier_id=chantier.id,
        fichier=fichier,
        client_nom=nom_final,
        source_type=source_type if source_type != "texte" else entites.get("source_type", "texte"),
        contenu_brut=contenu_brut,
        entites_extraites=json.dumps(entites, ensure_ascii=False),
        statut_note=entites.get("statut_suggere", "a_analyser"),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    pre_devis = construire_pre_devis_in(entites)
    return {
        "note": _serialiser_note(note),
        "entites": entites,
        "pre_devis_propose": pre_devis,
    }


@router.post("/notes-chantier", status_code=201, tags=["Notes de chantier"])
def creer_note_chantier(payload: NoteChantierCreateIn, db: Session = Depends(get_db)):
    return _creer_note_et_analyser(
        db=db,
        contenu_brut=payload.contenu_brut,
        client_nom=payload.client_nom,
        source_type=payload.source_type,
        fichier=payload.fichier,
        utiliser_llm=payload.utiliser_llm,
    )


@router.post("/notes-chantier/upload", status_code=201, tags=["Notes de chantier"])
async def uploader_note_chantier(
    file: UploadFile = File(...),
    utiliser_llm: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    brut_bytes = await file.read()
    if not brut_bytes:
        raise HTTPException(400, "Fichier note vide.")
    try:
        texte = brut_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = brut_bytes.decode("latin-1")

    nom_fichier = Path(file.filename or "note_upload.txt").name
    try:
        (dossier_uploads() / nom_fichier).write_bytes(brut_bytes)
    except OSError:
        pass

    return _creer_note_et_analyser(
        db=db,
        contenu_brut=texte,
        source_type="upload",
        fichier=nom_fichier,
        utiliser_llm=utiliser_llm,
    )


@router.post("/notes-chantier/{note_id}/analyser", tags=["Notes de chantier"])
def analyser_note_chantier(
    note_id: int,
    utiliser_llm: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    note = db.scalar(select(NoteChantier).where(NoteChantier.id == note_id))
    if not note:
        raise HTTPException(404, f"Note de chantier introuvable : {note_id}")

    catalogue = _catalogue_compact(db)
    entites = extraire_note_chantier(note.contenu_brut, catalogue, utiliser_llm=utiliser_llm)
    note.entites_extraites = json.dumps(entites, ensure_ascii=False)
    if not note.client_nom and entites.get("client"):
        note.client_nom = entites["client"]
    if note.statut_note != "valide":
        note.statut_note = entites.get("statut_suggere", note.statut_note)
    db.commit()
    db.refresh(note)
    return {
        "note": _serialiser_note(note),
        "entites": entites,
        "pre_devis_propose": construire_pre_devis_in(entites),
    }


# ===========================================================================
# 2. CRM & PLANNING POSES
# ===========================================================================

@router.get("/crm/dashboard", tags=["CRM"])
def crm_dashboard(db: Session = Depends(get_db)):
    tous_devis = list(db.scalars(select(Devis).order_by(Devis.date_emission.desc(), Devis.id.desc())))
    notes = list(db.scalars(select(NoteChantier)))
    mouvements = list(db.scalars(select(MouvementComptable)))

    pipeline = []
    par_statut: dict[str, int] = {}
    for st in ORDRE_PIPELINE:
        filtres = [d for d in tous_devis if d.statut == st]
        par_statut[st] = len(filtres)
        pipeline.append({
            "statut": st,
            "nombre": len(filtres),
            "montant_ht": round(sum(float(d.total_ht or 0) for d in filtres), 2),
        })

    en_cours = sum(par_statut.get(s, 0) for s in ("brouillon", "a_refaire", "envoye", "en_attente", "relance"))
    denom = par_statut.get("signe", 0) + par_statut.get("perdu", 0) + par_statut.get("envoye", 0)
    taux_signature = round((par_statut.get("signe", 0) / denom) * 100.0, 1) if denom > 0 else 0.0
    ca_signe_ht = round(sum(float(d.total_ht or 0) for d in tous_devis if d.statut == "signe"), 2)
    ca_encaisse_ht = round(
        sum(float(m.montant_ht or 0) for m in mouvements if m.journal == "BQ" and m.sens == "entree"),
        2,
    )

    devis_recents = [
        {
            "numero": d.numero,
            "date_emission": d.date_emission.isoformat() if d.date_emission else None,
            "client": d.client,
            "ville": d.ville,
            "objet": d.objet,
            "statut": d.statut,
            "nb_relances": d.nb_relances,
            "attestation_tva": d.attestation_tva,
            "total_ht": float(d.total_ht or 0),
            "total_ttc": float(d.total_ttc or 0),
            "taux_tva_resume": d.taux_tva_resume,
            "valide_par_bruno": d.valide_par_bruno,
            "source_import": d.source_import,
        }
        for d in tous_devis[:25]
    ]

    return {
        "devis_total": len(tous_devis),
        "en_cours": en_cours,
        "taux_signature": taux_signature,
        "ca_signe_ht": ca_signe_ht,
        "ca_encaisse_ht": ca_encaisse_ht,
        "pipeline": pipeline,
        "notes_compteurs": _compteurs_notes(notes),
        "doublons_detectes": get_doublons_detectes(),
        "devis_recents": devis_recents,
    }


@router.get("/crm/clients", tags=["CRM"])
def lister_clients_crm(db: Session = Depends(get_db)):
    clients = list(
        db.scalars(
            select(Client)
            .options(joinedload(Client.chantiers))
            .order_by(Client.nom)
        ).unique()
    )
    tous_devis = list(db.scalars(select(Devis).order_by(Devis.date_emission.desc())))
    toutes_notes = list(db.scalars(select(NoteChantier).order_by(NoteChantier.id.desc())))
    toutes_poses = list(db.scalars(select(PlanningPose).order_by(PlanningPose.id)))

    devis_par_client: dict[str, list[Devis]] = defaultdict(list)
    for d in tous_devis:
        devis_par_client[d.client.lower()].append(d)

    notes_par_client: dict[str, list[NoteChantier]] = defaultdict(list)
    for n in toutes_notes:
        notes_par_client[n.client_nom.lower()].append(n)

    poses_par_client: dict[str, list[PlanningPose]] = defaultdict(list)
    for p in toutes_poses:
        poses_par_client[p.client_nom.lower()].append(p)

    resultat = []
    for c in clients:
        cle = c.nom.lower()
        c_devis = devis_par_client.get(cle, [])
        c_notes = notes_par_client.get(cle, [])
        c_poses = poses_par_client.get(cle, [])
        resultat.append({
            "id": c.id,
            "nom": c.nom,
            "type_client": c.type_client,
            "telephone": c.telephone,
            "email": c.email,
            "nb_devis": len(c_devis),
            "ca_signe_ht": round(sum(float(d.total_ht or 0) for d in c_devis if d.statut == "signe"), 2),
            "chantiers": [
                {
                    "id": ch.id,
                    "adresse": ch.adresse,
                    "ville": ch.ville,
                    "annee_construction": ch.annee_construction,
                    "est_local_pro": ch.est_local_pro,
                    "etage": ch.etage,
                    "sans_ascenseur": ch.sans_ascenseur,
                    "acces_difficile": ch.acces_difficile,
                    "zone_abf": ch.zone_abf,
                }
                for ch in c.chantiers
            ],
            "devis": [
                {
                    "numero": d.numero,
                    "date_emission": d.date_emission.isoformat() if d.date_emission else None,
                    "objet": d.objet,
                    "statut": d.statut,
                    "total_ht": float(d.total_ht or 0),
                    "total_ttc": float(d.total_ttc or 0),
                }
                for d in c_devis
            ],
            "notes": [
                {
                    "id": n.id,
                    "fichier": n.fichier,
                    "source_type": n.source_type,
                    "statut_note": n.statut_note,
                }
                for n in c_notes
            ],
            "planning": [
                {
                    "id": p.id,
                    "semaine": p.semaine,
                    "jour": p.jour,
                    "equipe": p.equipe,
                    "ouvrage": p.ouvrage,
                    "heures_prevues": float(p.heures_prevues or 0),
                    "heures_reelles": float(p.heures_reelles) if p.heures_reelles is not None else None,
                    "note_incident": p.note_incident,
                }
                for p in c_poses
            ],
        })
    return resultat


@router.get("/crm/planning", tags=["CRM"])
def lister_planning_poses(db: Session = Depends(get_db)):
    poses = list(db.scalars(select(PlanningPose).order_by(PlanningPose.id)))
    par_ouvrage: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"poses": 0, "prevues": 0.0, "reelles": 0.0, "sav": 0}
    )

    poses_out = []
    sans_reel = 0
    total_prev = 0.0
    total_reel = 0.0
    nb_sav = 0

    for p in poses:
        prev = float(p.heures_prevues or 0)
        reel = float(p.heures_reelles) if p.heures_reelles is not None else None
        ecart = round(reel - prev, 2) if reel is not None else None
        est_sav = "sav" in (p.note_incident or "").lower()
        if est_sav:
            nb_sav += 1
            par_ouvrage[p.ouvrage]["sav"] += 1

        if reel is None:
            sans_reel += 1
        else:
            total_prev += prev
            total_reel += reel
            par_ouvrage[p.ouvrage]["poses"] += 1
            par_ouvrage[p.ouvrage]["prevues"] += prev
            par_ouvrage[p.ouvrage]["reelles"] += reel

        poses_out.append({
            "id": p.id,
            "devis_id": p.devis_id,
            "semaine": p.semaine,
            "jour": p.jour,
            "equipe": p.equipe,
            "client_nom": p.client_nom,
            "adresse": p.adresse,
            "ouvrage": p.ouvrage,
            "heures_prevues": prev,
            "heures_reelles": reel,
            "ecart_heures": ecart,
            "note_incident": p.note_incident,
        })

    stats_ouvrage = sorted(
        (
            {
                "ouvrage": k,
                "poses": v["poses"],
                "prevues": round(v["prevues"], 2),
                "reelles": round(v["reelles"], 2),
                "ecart_heures": round(v["reelles"] - v["prevues"], 2),
                "ecart_pct": round((v["reelles"] / v["prevues"] - 1.0) * 100.0, 1) if v["prevues"] > 0 else 0.0,
                "sav": v["sav"],
            }
            for k, v in par_ouvrage.items()
        ),
        key=lambda s: -s["ecart_pct"],
    )

    return {
        "poses": poses_out,
        "resume": {
            "total_poses": len(poses),
            "poses_terminees": len(poses) - sans_reel,
            "sans_heures_reelles": sans_reel,
            "heures_prevues_totales": round(total_prev, 2),
            "heures_reelles_totales": round(total_reel, 2),
            "ecart_total_heures": round(total_reel - total_prev, 2),
            "nb_incidents_sav": nb_sav,
        },
        "par_ouvrage": stats_ouvrage,
    }


# ===========================================================================
# 3. COMPTABILITÉ, TVA & MARGES RÉELLES
# ===========================================================================

def _calculer_synthese_compta(db: Session) -> dict[str, Any]:
    mouvements = list(db.scalars(select(MouvementComptable)))
    factures = list(db.scalars(select(FactureFournisseur)))
    tous_devis = list(db.scalars(select(Devis).options(joinedload(Devis.lignes))).unique())
    poses = list(db.scalars(select(PlanningPose)))

    mois_data = {m: {"facture": 0.0, "encaisse": 0.0, "achats": 0.0} for m in range(1, 13)}
    tva_collectee = 0.0
    tva_deductible_ac = 0.0
    ca_par_client: dict[str, float] = defaultdict(float)

    for m in mouvements:
        mois_num = m.date_operation.month if m.date_operation else 1
        ht = float(m.montant_ht or 0)
        tva = float(m.montant_tva or 0)
        if m.journal == "VE":
            mois_data[mois_num]["facture"] += ht
            tva_collectee += tva
            if m.client_ou_tiers:
                ca_par_client[m.client_ou_tiers] += ht
        elif m.journal == "BQ" and m.sens == "entree":
            mois_data[mois_num]["encaisse"] += ht
        elif m.journal == "AC":
            mois_data[mois_num]["achats"] += ht
            tva_deductible_ac += tva

    tva_deductible_factures = sum(float(f.tva_20 or 0) for f in factures)
    tva_deductible = round(tva_deductible_ac if tva_deductible_ac > 0 else tva_deductible_factures, 2)
    tva_collectee = round(tva_collectee, 2)
    solde_tva = round(tva_collectee - tva_deductible, 2)

    serie_mensuelle = [
        {
            "mois": MOIS_FR[i - 1],
            "mois_num": i,
            "facture": round(mois_data[i]["facture"], 2),
            "encaisse": round(mois_data[i]["encaisse"], 2),
            "achats": round(mois_data[i]["achats"], 2),
        }
        for i in range(1, 13)
    ]

    facture_ht = round(sum(x["facture"] for x in serie_mensuelle), 2)
    encaisse_ht = round(sum(x["encaisse"] for x in serie_mensuelle), 2)
    achats_ht = round(sum(x["achats"] for x in serie_mensuelle), 2)
    reste_a_encaisser = round(max(0.0, facture_ht - encaisse_ht), 2)

    # Marges réelles par chantier/client (CA vs coût achats estimé/réel + heures réelles de pose)
    ratio_achats_global = (achats_ht / facture_ht) if facture_ht > 0 else 0.45
    ratio_achats_global = min(max(ratio_achats_global, 0.25), 0.70)

    heures_par_client: dict[str, dict[str, float]] = defaultdict(lambda: {"prevues": 0.0, "reelles": 0.0})
    for p in poses:
        cle = p.client_nom.strip()
        if not cle:
            continue
        heures_par_client[cle]["prevues"] += float(p.heures_prevues or 0)
        heures_par_client[cle]["reelles"] += float(p.heures_reelles if p.heures_reelles is not None else (p.heures_prevues or 0))

    devis_signes_par_client: dict[str, list[Devis]] = defaultdict(list)
    for d in tous_devis:
        if d.statut == "signe" or d.client in ca_par_client:
            devis_signes_par_client[d.client].append(d)

    tous_clients_marge = sorted(set(ca_par_client.keys()) | set(heures_par_client.keys()))
    marges_chantiers = []
    for nom_client in tous_clients_marge:
        ca_fact = round(ca_par_client.get(nom_client, 0.0), 2)
        if ca_fact == 0.0:
            ca_fact = round(sum(float(d.total_ht or 0) for d in devis_signes_par_client.get(nom_client, [])), 2)
        if ca_fact == 0.0:
            continue

        # Si des lignes détaillées avec pu_achat_ht existent sur les devis du client, on les utilise
        cout_achats_exact = sum(
            float(l.pu_achat_ht or 0) * l.quantite
            for d in devis_signes_par_client.get(nom_client, [])
            for l in d.lignes
            if float(l.pu_achat_ht or 0) > 0
        )
        cout_achats = round(cout_achats_exact if cout_achats_exact > 0 else ca_fact * ratio_achats_global, 2)

        h_info = heures_par_client.get(nom_client, {"prevues": 0.0, "reelles": 0.0})
        heures_reelles = round(h_info["reelles"], 2)
        cout_mo_reelle = round(heures_reelles * TAUX_HORAIRE_MO_REEL, 2)
        marge_reelle = round(ca_fact - cout_achats - cout_mo_reelle, 2)
        taux_marge = round((marge_reelle / ca_fact) * 100.0, 1) if ca_fact > 0 else 0.0

        # Estimation part encaissée proportionnelle si encaissements non ventilés par client dans BQ
        ratio_enc = (encaisse_ht / facture_ht) if facture_ht > 0 else 0.0
        ca_encaisse = round(ca_fact * min(ratio_enc, 1.0), 2)

        marges_chantiers.append({
            "client": nom_client,
            "ca_facture_ht": ca_fact,
            "ca_encaisse": ca_encaisse,
            "cout_achats": cout_achats,
            "heures_prevues": round(h_info["prevues"], 2),
            "heures_reelles": heures_reelles,
            "cout_mo_reelle": cout_mo_reelle,
            "marge_reelle_ht": marge_reelle,
            "taux_marge_pct": taux_marge,
        })

    marges_chantiers.sort(key=lambda x: -x["ca_facture_ht"])

    return {
        "serie_mensuelle": serie_mensuelle,
        "totaux": {
            "facture_ht": facture_ht,
            "encaisse_ht": encaisse_ht,
            "achats_ht": achats_ht,
            "reste_a_encaisser": reste_a_encaisser,
        },
        "tva_collectee": tva_collectee,
        "tva_deductible": tva_deductible,
        "solde_tva": solde_tva,
        "nb_mouvements": len(mouvements),
        "marges_chantiers": marges_chantiers,
    }


@router.get("/comptabilite/synthese", tags=["Comptabilité"])
def synthese_comptabilite(db: Session = Depends(get_db)):
    return _calculer_synthese_compta(db)


@router.post("/comptabilite/import-csv", tags=["Comptabilité"])
async def importer_csv_comptabilite(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    contenu = await file.read()
    if not contenu:
        raise HTTPException(400, "Fichier CSV vide.")
    nom_fichier = Path(file.filename or "export_compta.csv").name
    try:
        (dossier_uploads() / nom_fichier).write_bytes(contenu)
    except OSError:
        pass

    resume_import = importer_csv_compta(db, contenu, source_nom=nom_fichier)
    return {
        "fichier": nom_fichier,
        "import": resume_import,
        "synthese": _calculer_synthese_compta(db),
    }


# ===========================================================================
# 4. FACTURES FOURNISSEURS (Liste + Scanner OCR / contrôle accord)
# ===========================================================================

def _serialiser_facture(f: FactureFournisseur, pieces_compta: set[str]) -> dict[str, Any]:
    return {
        "id": f.id,
        "fournisseur_id": f.fournisseur_id,
        "fournisseur_nom": f.fournisseur_nom,
        "numero_facture": f.numero_facture,
        "date_facture": f.date_facture.isoformat() if f.date_facture else None,
        "total_ht": float(f.total_ht or 0),
        "tva_20": float(f.tva_20 or 0),
        "total_ttc": float(f.total_ttc or 0),
        "statut_paiement": f.statut_paiement,
        "mention_manuscrite": f.mention_manuscrite,
        "chemin_scan": f.chemin_scan,
        "calcul_juste": f.calcul_juste,
        "ecart_accord_pct": f.ecart_accord_pct,
        "dans_compta": f.numero_facture.upper() in pieces_compta,
        "lignes": [
            {
                "id": l.id,
                "ref_fournisseur_brute": l.ref_fournisseur_brute,
                "produit_ref_canonique": l.produit_ref_canonique,
                "designation": l.designation,
                "quantite": l.quantite,
                "pu_ht_facture": float(l.pu_ht_facture or 0),
                "ecart_accord_ht": float(l.ecart_accord_ht) if l.ecart_accord_ht is not None else None,
            }
            for l in f.lignes
        ],
    }


def _resoudre_fournisseur_db(db: Session, nom_fournisseur: str) -> Fournisseur | None:
    canon = normaliser_fournisseur_externe(nom_fournisseur)
    fournisseurs = list(db.scalars(select(Fournisseur).options(joinedload(Fournisseur.accords))).unique())
    for f in fournisseurs:
        if f.nom.lower() == canon.lower() or f.nom.lower() == nom_fournisseur.lower():
            return f
        try:
            aliases = json.loads(f.alias_factures or "[]")
        except json.JSONDecodeError:
            aliases = []
        if any(str(a).lower() == nom_fournisseur.lower() or str(a).lower() in nom_fournisseur.lower() for a in aliases):
            return f
    return None


@router.get("/factures-fournisseurs", tags=["Factures fournisseurs"])
def lister_factures_fournisseurs(db: Session = Depends(get_db)):
    factures = list(
        db.scalars(
            select(FactureFournisseur)
            .options(joinedload(FactureFournisseur.lignes))
            .order_by(FactureFournisseur.date_facture.desc(), FactureFournisseur.id.desc())
        ).unique()
    )
    pieces = {
        m.piece_ref.strip().upper()
        for m in db.scalars(select(MouvementComptable))
        if m.piece_ref
    }
    return [_serialiser_facture(f, pieces) for f in factures]


@router.post("/factures-fournisseurs/scanner", status_code=201, tags=["Factures fournisseurs"])
async def scanner_facture_fournisseur(
    file: UploadFile = File(...),
    utiliser_llm: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    contenu = await file.read()
    if not contenu:
        raise HTTPException(400, "Fichier scan vide.")

    nom_fichier = Path(file.filename or "facture_scan.jpg").name
    chemin_archive = dossier_uploads() / nom_fichier
    try:
        chemin_archive.write_bytes(contenu)
        chemin_stocke = str(chemin_archive)
    except OSError:
        chemin_stocke = nom_fichier

    catalogue = _catalogue_compact(db)
    extrait = extraire_facture_scan(nom_fichier, contenu, catalogue, utiliser_llm=utiliser_llm)

    fournisseur_obj = _resoudre_fournisseur_db(db, extrait["fournisseur"])
    if not fournisseur_obj:
        fournisseur_obj = Fournisseur(
            nom=extrait["fournisseur"],
            interne=False,
            alias_factures=json.dumps([extrait["fournisseur"]], ensure_ascii=False),
        )
        db.add(fournisseur_obj)
        db.flush()

    jour = date.today()
    remise_accord_pct = 0.0
    for acc in db.scalars(select(Accord).where(Accord.fournisseur_id == fournisseur_obj.id)):
        if accord_en_vigueur(acc, jour):
            remise_accord_pct = float(acc.remise_pct or 0.0)
            break

    produits_par_ref = {p.ref: p for p in db.scalars(select(Produit))}
    ecarts_pct: list[float] = []
    lignes_orm: list[FactureLigne] = []

    for l in extrait["lignes"]:
        ref_canon = l.get("produit_ref_canonique")
        ecart_ht = None
        if ref_canon and ref_canon in produits_par_ref:
            prix_attendu = float(produits_par_ref[ref_canon].prix_achat_ht) * (1.0 - remise_accord_pct / 100.0)
            if prix_attendu > 0 and float(l["pu_ht_facture"]) > 0:
                ecart_ht = round(float(l["pu_ht_facture"]) - prix_attendu, 2)
                ecarts_pct.append(round((float(l["pu_ht_facture"]) / prix_attendu - 1.0) * 100.0, 1))
        lignes_orm.append(FactureLigne(
            ref_fournisseur_brute=l["ref_fournisseur_brute"],
            produit_ref_canonique=ref_canon if (ref_canon in produits_par_ref) else None,
            designation=l["designation"],
            quantite=l["quantite"],
            pu_ht_facture=Decimal(str(l["pu_ht_facture"])),
            ecart_accord_ht=Decimal(str(ecart_ht)) if ecart_ht is not None else None,
        ))

    ecart_max = max(ecarts_pct, key=abs) if ecarts_pct else None
    dt_facture = _date_suivi(extrait.get("date_facture")) or date.today()

    # Si une facture portant déjà ce numéro existe, on la met à jour proprement plutôt que de lever une erreur SQL
    existante = db.scalar(
        select(FactureFournisseur)
        .options(joinedload(FactureFournisseur.lignes))
        .where(FactureFournisseur.numero_facture == extrait["numero_facture"])
    )
    if existante:
        existante.fournisseur_id = fournisseur_obj.id
        existante.fournisseur_nom = fournisseur_obj.nom
        existante.date_facture = dt_facture
        existante.total_ht = Decimal(str(extrait["total_ht"]))
        existante.tva_20 = Decimal(str(extrait["tva_20"]))
        existante.total_ttc = Decimal(str(extrait["total_ttc"]))
        existante.statut_paiement = extrait["statut_paiement"]
        existante.mention_manuscrite = extrait["mention_manuscrite"]
        existante.chemin_scan = chemin_stocke
        existante.calcul_juste = bool(extrait["calcul_juste"])
        existante.ecart_accord_pct = ecart_max
        existante.lignes.clear()
        existante.lignes.extend(lignes_orm)
        facture = existante
    else:
        facture = FactureFournisseur(
            fournisseur_id=fournisseur_obj.id,
            fournisseur_nom=fournisseur_obj.nom,
            numero_facture=extrait["numero_facture"],
            date_facture=dt_facture,
            total_ht=Decimal(str(extrait["total_ht"])),
            tva_20=Decimal(str(extrait["tva_20"])),
            total_ttc=Decimal(str(extrait["total_ttc"])),
            statut_paiement=extrait["statut_paiement"],
            mention_manuscrite=extrait["mention_manuscrite"],
            chemin_scan=chemin_stocke,
            calcul_juste=bool(extrait["calcul_juste"]),
            ecart_accord_pct=ecart_max,
            lignes=lignes_orm,
        )
        db.add(facture)

    db.commit()
    db.refresh(facture)

    pieces = {
        m.piece_ref.strip().upper()
        for m in db.scalars(select(MouvementComptable))
        if m.piece_ref
    }
    res = _serialiser_facture(facture, pieces)
    res["methode_extraction"] = extrait.get("methode_extraction", "deterministe")
    return res
