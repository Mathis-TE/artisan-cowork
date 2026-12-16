"""Modules métier repris de Daryl : planning des poses, comptabilité (synthèse, import CSV), factures fournisseurs."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .database import get_db
from .engine.alerts import accord_en_vigueur
from .models import Accord, FactureFournisseur, FactureLigne, Fournisseur, MouvementComptable, PlanningPose, Produit
from .routes_affaires import IMAGES, _appeler_service, _lire_envoi, chat_optionnel
from .services.factures import appelant_facture, calcul_juste, extraire_facture, ref_catalogue, statut_paiement
from .services.ingestion import date_fr, importer_csv_compta, normaliser_fournisseur_externe
from .services.ocr import lire_image

router = APIRouter()

MOIS_FR = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
TAUX_HORAIRE_MO_REEL = 55.0  # coût horaire de la main-d'œuvre de l'atelier (€ HT/h)


# ---------- Planning des poses ----------
@router.get("/crm/planning", tags=["Planning"])
def planning_poses(db: Session = Depends(get_db)):
    """Poses prévues et réalisées : écarts d'heures par ouvrage et retours SAV."""
    par_ouvrage: dict[str, dict[str, float]] = defaultdict(lambda: {"poses": 0, "prevues": 0.0, "reelles": 0.0, "sav": 0})
    poses, prev_tot, reel_tot, sans_reel, sav = [], 0.0, 0.0, 0, 0
    for p in db.scalars(select(PlanningPose).order_by(PlanningPose.id)):
        prev = float(p.heures_prevues or 0)
        reel = float(p.heures_reelles) if p.heures_reelles is not None else None
        est_sav = "sav" in (p.note_incident or "").lower()
        sav += est_sav
        par_ouvrage[p.ouvrage]["sav"] += est_sav
        if reel is None:
            sans_reel += 1
        else:
            prev_tot, reel_tot = prev_tot + prev, reel_tot + reel
            o = par_ouvrage[p.ouvrage]
            o["poses"], o["prevues"], o["reelles"] = o["poses"] + 1, o["prevues"] + prev, o["reelles"] + reel
        poses.append(pose_out(p))
    stats = sorted(({"ouvrage": k, "poses": v["poses"], "prevues": round(v["prevues"], 2),
                     "reelles": round(v["reelles"], 2), "ecart_heures": round(v["reelles"] - v["prevues"], 2),
                     "ecart_pct": round((v["reelles"] / v["prevues"] - 1) * 100, 1) if v["prevues"] else 0.0,
                     "sav": v["sav"]} for k, v in par_ouvrage.items()), key=lambda s: -s["ecart_pct"])
    return {"poses": poses, "par_ouvrage": stats, "resume": {
        "total_poses": len(poses), "poses_terminees": len(poses) - sans_reel, "sans_heures_reelles": sans_reel,
        "heures_prevues_totales": round(prev_tot, 2), "heures_reelles_totales": round(reel_tot, 2),
        "ecart_total_heures": round(reel_tot - prev_tot, 2), "nb_incidents_sav": sav}}


class PoseIn(BaseModel):
    semaine: str = ""  # vide : pose à planifier
    jour: str = ""
    equipe: str = ""
    client_nom: str = ""
    adresse: str = ""
    ouvrage: str = Field(min_length=1)
    heures_prevues: float = Field(ge=0)
    heures_reelles: float | None = Field(default=None, ge=0)  # vide : pose pas encore faite
    note_incident: str = ""
    affaire_id: int | None = None


def pose_out(p: PlanningPose) -> dict[str, Any]:
    reel = float(p.heures_reelles) if p.heures_reelles is not None else None
    return {"id": p.id, "affaire_id": p.affaire_id, "semaine": p.semaine, "jour": p.jour, "equipe": p.equipe,
            "client_nom": p.client_nom, "adresse": p.adresse, "ouvrage": p.ouvrage,
            "heures_prevues": float(p.heures_prevues or 0), "heures_reelles": reel,
            "ecart_heures": round(reel - float(p.heures_prevues or 0), 2) if reel is not None else None,
            "note_incident": p.note_incident}


def _pose_ou_404(id: int, db: Session) -> PlanningPose:
    p = db.get(PlanningPose, id)
    if not p:
        raise HTTPException(404, f"Pose introuvable : {id}")
    return p


def _appliquer_pose(p: PlanningPose, payload: PoseIn) -> None:
    for champ, valeur in payload.model_dump().items():
        if champ in ("heures_prevues", "heures_reelles"):
            valeur = Decimal(str(valeur)) if valeur is not None else None
        setattr(p, champ, valeur.strip() if isinstance(valeur, str) else valeur)


@router.post("/crm/planning/poses", status_code=201, tags=["Planning"])
def ajouter_pose(payload: PoseIn, db: Session = Depends(get_db)):
    p = PlanningPose()
    _appliquer_pose(p, payload)
    db.add(p)
    db.commit()
    return pose_out(p)


@router.put("/crm/planning/poses/{id}", tags=["Planning"])
def modifier_pose(id: int, payload: PoseIn, db: Session = Depends(get_db)):
    p = _pose_ou_404(id, db)
    _appliquer_pose(p, payload)
    db.commit()
    return pose_out(p)


@router.delete("/crm/planning/poses/{id}", status_code=204, tags=["Planning"])
def supprimer_pose(id: int, db: Session = Depends(get_db)):
    db.delete(_pose_ou_404(id, db))
    db.commit()
    return Response(status_code=204)


# ---------- Comptabilité ----------
def synthese(db: Session) -> dict[str, Any]:
    mouvements = list(db.scalars(select(MouvementComptable)))
    mois = {m: {"facture": 0.0, "encaisse": 0.0, "achats": 0.0} for m in range(1, 13)}
    tva_collectee = tva_deductible = 0.0
    ca_client: dict[str, float] = defaultdict(float)
    for m in mouvements:
        ht, tva, n = float(m.montant_ht or 0), float(m.montant_tva or 0), m.date_operation.month
        if m.journal == "VE":
            mois[n]["facture"] += ht
            tva_collectee += tva
            if m.client_ou_tiers:
                ca_client[m.client_ou_tiers] += ht
        elif m.journal == "BQ" and m.sens == "entree":
            mois[n]["encaisse"] += ht
        elif m.journal == "AC":
            mois[n]["achats"] += ht
            tva_deductible += tva
    serie = [{"mois": MOIS_FR[i - 1], "mois_num": i, **{k: round(v, 2) for k, v in mois[i].items()}} for i in range(1, 13)]
    facture, encaisse, achats = (round(sum(x[k] for x in serie), 2) for k in ("facture", "encaisse", "achats"))

    # Marge réelle par client : CA facturé - achats (au prorata global) - heures réellement posées.
    ratio_achats = min(max(achats / facture if facture else 0.45, 0.25), 0.70)
    heures: dict[str, float] = defaultdict(float)
    prevues: dict[str, float] = defaultdict(float)
    for p in db.scalars(select(PlanningPose)):
        if p.client_nom.strip():
            prevues[p.client_nom.strip()] += float(p.heures_prevues or 0)
            heures[p.client_nom.strip()] += float(p.heures_reelles if p.heures_reelles is not None else p.heures_prevues or 0)
    marges = []
    for client, ca in sorted(ca_client.items(), key=lambda x: -x[1]):
        achats_client = round(ca * ratio_achats, 2)
        mo = round(heures.get(client, 0.0) * TAUX_HORAIRE_MO_REEL, 2)
        marge = round(ca - achats_client - mo, 2)
        marges.append({"client": client, "ca_facture_ht": round(ca, 2), "cout_achats": achats_client,
                       "heures_prevues": round(prevues.get(client, 0.0), 2), "heures_reelles": round(heures.get(client, 0.0), 2),
                       "cout_mo_reelle": mo, "marge_reelle_ht": marge,
                       "taux_marge_pct": round(marge / ca * 100, 1) if ca else 0.0})
    return {"serie_mensuelle": serie, "nb_mouvements": len(mouvements), "marges_chantiers": marges,
            "totaux": {"facture_ht": facture, "encaisse_ht": encaisse, "achats_ht": achats,
                       "reste_a_encaisser": round(max(0.0, facture - encaisse), 2)},
            "tva_collectee": round(tva_collectee, 2), "tva_deductible": round(tva_deductible, 2),
            "solde_tva": round(tva_collectee - tva_deductible, 2)}


@router.get("/comptabilite/synthese", tags=["Comptabilité"])
def synthese_comptabilite(db: Session = Depends(get_db)):
    return synthese(db)


@router.post("/comptabilite/import-csv", tags=["Comptabilité"])
async def importer_csv(fichier: UploadFile = File(...), db: Session = Depends(get_db)):
    """Import de l'export du cabinet comptable. Les écritures déjà présentes sont ignorées."""
    contenu = await fichier.read()
    if not contenu:
        raise HTTPException(400, "Fichier CSV vide.")
    return {"import": importer_csv_compta(db, contenu, fichier.filename or "export.csv"), "synthese": synthese(db)}


# ---------- Factures fournisseurs ----------
def facture_out(f: FactureFournisseur, pieces: dict[str, str]) -> dict[str, Any]:
    return {"id": f.id, "fournisseur_nom": f.fournisseur_nom, "numero_facture": f.numero_facture,
            "date_facture": f.date_facture.isoformat(), "total_ht": float(f.total_ht or 0), "tva_20": float(f.tva_20 or 0),
            "total_ttc": float(f.total_ttc or 0), "statut_paiement": f.statut_paiement,
            "mention_manuscrite": f.mention_manuscrite, "chemin_scan": f.chemin_scan, "calcul_juste": f.calcul_juste,
            "ecart_accord_pct": f.ecart_accord_pct, "dans_compta": f.numero_facture.upper() in pieces,
            "comptabilisee": pieces.get(f.numero_facture.upper()),
            "lignes": [{"ref_fournisseur_brute": l.ref_fournisseur_brute, "produit_ref_canonique": l.produit_ref_canonique,
                        "designation": l.designation, "quantite": l.quantite, "pu_ht_facture": float(l.pu_ht_facture or 0),
                        "ecart_accord_ht": float(l.ecart_accord_ht) if l.ecart_accord_ht is not None else None}
                       for l in f.lignes]}


SOURCE_SCAN = "scan"


def _pieces(db: Session) -> dict[str, str]:
    """Pièce comptable -> « export » (saisie par le cabinet) ou « scan » (passée depuis une facture scannée)."""
    pieces: dict[str, str] = {}
    for m in db.scalars(select(MouvementComptable)):
        if m.piece_ref:
            cle = m.piece_ref.strip().upper()
            if pieces.get(cle) != "export":
                pieces[cle] = SOURCE_SCAN if m.source_import == SOURCE_SCAN else "export"
    return pieces


def comptabiliser(db: Session, f: FactureFournisseur) -> None:
    """Passe la facture au journal des achats (AC), sauf si le cabinet l'a déjà saisie ou si ses totaux sont faux.
    L'écriture du scan est mise à jour à chaque nouveau scan ; l'export du cabinet la remplacera ensuite."""
    ecritures = [m for m in db.scalars(select(MouvementComptable).where(MouvementComptable.journal == "AC"))
                 if m.piece_ref.strip().upper() == f.numero_facture.upper()]
    if any(m.source_import != SOURCE_SCAN for m in ecritures):
        return
    for m in ecritures:
        db.delete(m)
    if not f.calcul_juste:
        return
    ht, tva = Decimal(str(f.total_ht or 0)), Decimal(str(f.tva_20 or 0))
    db.add(MouvementComptable(sens="sortie", journal="AC", date_operation=f.date_facture,
                              libelle=f"{f.fournisseur_nom} fact. {f.numero_facture} (scan)",
                              client_ou_tiers=f.fournisseur_nom, piece_ref=f.numero_facture, montant_ht=ht,
                              taux_tva=20.0, montant_tva=tva, montant_ttc=Decimal(str(f.total_ttc or 0)) or ht + tva,
                              source_import=SOURCE_SCAN))


@router.get("/factures-fournisseurs", tags=["Factures fournisseurs"])
def lister_factures(db: Session = Depends(get_db)):
    q = select(FactureFournisseur).options(selectinload(FactureFournisseur.lignes)).order_by(
        FactureFournisseur.date_facture.desc(), FactureFournisseur.id.desc())
    pieces = _pieces(db)
    return [facture_out(f, pieces) for f in db.scalars(q)]


@router.post("/factures-fournisseurs/scanner", status_code=201, tags=["Factures fournisseurs"])
async def scanner_facture(fichier: UploadFile = File(...), db: Session = Depends(get_db), chat=Depends(chat_optionnel)):
    """Photo de facture -> OCR -> lecture structurée par le copilote -> contrôle du calcul et des prix négociés."""
    if chat is None:
        raise HTTPException(503, "Copilote non configuré : impossible de lire la facture.")
    contenu, mime, nom = await _lire_envoi(fichier, IMAGES, 10)
    texte = _appeler_service(lire_image, contenu, mime)
    ex = _appeler_service(extraire_facture, texte, appelant_facture(chat))

    nom_fournisseur = normaliser_fournisseur_externe(ex.fournisseur)
    fournisseur = db.scalar(select(Fournisseur).where(Fournisseur.nom.ilike(nom_fournisseur)))
    remise = 0.0
    if fournisseur:
        for a in db.scalars(select(Accord).where(Accord.fournisseur_id == fournisseur.id)):
            if accord_en_vigueur(a, date.today()):
                remise = float(a.remise_pct or 0)
    produits = {p.ref: p for p in db.scalars(select(Produit))}
    lignes, ecarts = [], []
    for l in ex.lignes:
        ref = ref_catalogue(l.ref_fournisseur_brute, set(produits))
        ecart = None
        if ref and l.pu_ht > 0:
            attendu = float(produits[ref].prix_achat_ht) * (1 - remise / 100)
            ecart = round(l.pu_ht - attendu, 2)
            ecarts.append(round((l.pu_ht / attendu - 1) * 100, 1))
        lignes.append(FactureLigne(ref_fournisseur_brute=l.ref_fournisseur_brute, produit_ref_canonique=ref,
                                   designation=l.designation, quantite=l.quantite, pu_ht_facture=Decimal(str(l.pu_ht)),
                                   ecart_accord_ht=Decimal(str(ecart)) if ecart is not None else None))

    champs = dict(fournisseur_id=fournisseur.id if fournisseur else None, fournisseur_nom=nom_fournisseur,
                  date_facture=date_fr(ex.date_facture) or date.today(), total_ht=Decimal(str(ex.total_ht)),
                  tva_20=Decimal(str(ex.tva)), total_ttc=Decimal(str(ex.total_ttc)),
                  statut_paiement=statut_paiement(ex.mention_manuscrite), mention_manuscrite=ex.mention_manuscrite,
                  chemin_scan=nom, calcul_juste=calcul_juste(ex),
                  ecart_accord_pct=max(ecarts, key=abs) if ecarts else None)
    facture = db.scalar(select(FactureFournisseur).where(FactureFournisseur.numero_facture == ex.numero_facture))
    if facture:  # même numéro : on met à jour au lieu de dupliquer
        for k, v in champs.items():
            setattr(facture, k, v)
        facture.lignes = lignes
    else:
        facture = FactureFournisseur(numero_facture=ex.numero_facture, lignes=lignes, **champs)
        db.add(facture)
    db.flush()
    comptabiliser(db, facture)
    db.commit()
    return facture_out(facture, _pieces(db))
