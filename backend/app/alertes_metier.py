"""Alertes calculées depuis la base : factures scannées, devis restés sans réponse, dérives du planning des poses.

Rien n'est figé : chaque alerte disparaît quand sa cause est réglée (avoir reçu, devis signé, temps de pose revu).
"""
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import schemas
from .models import Devis, FactureFournisseur, PlanningPose

SEUIL_ECART_TARIF_PCT = 5.0
DELAI_SANS_REPONSE_JOURS = 15
SEUIL_DERIVE_POSE_PCT = 10.0
MIN_POSES_DERIVE = 3
STATUTS_EN_ATTENTE = ("envoye", "en_attente", "relance")


def _pct(x: float) -> str:
    return f"{x:+.1f} %".replace(".", ",")


def alertes_factures(db: Session) -> list[schemas.AlerteOut]:
    alertes = []
    q = select(FactureFournisseur).options(selectinload(FactureFournisseur.lignes))
    for f in db.scalars(q):
        source = f"Facture scannée {f.numero_facture} · {f.fournisseur_nom}"
        if not f.calcul_juste:
            alertes.append(schemas.AlerteOut(
                id=f"facture-calcul-{f.numero_facture}", severite="critique", module="Factures",
                titre=f"{f.numero_facture} : totaux incohérents",
                detail="Le total ne correspond pas à la somme des lignes : facture pas passée en comptabilité.",
                source=source))
        if f.statut_paiement == "avoir_attendu":
            alertes.append(schemas.AlerteOut(
                id=f"facture-avoir-{f.numero_facture}", severite="moderee", module="Factures",
                titre=f"{f.numero_facture} : avoir attendu de {f.fournisseur_nom}",
                detail=f"Mention manuscrite « {f.mention_manuscrite} » : relancer le fournisseur.", source=source))
        if f.ecart_accord_pct is not None and f.ecart_accord_pct > SEUIL_ECART_TARIF_PCT:
            alertes.append(schemas.AlerteOut(
                id=f"facture-ecart-{f.numero_facture}", severite="moderee", module="Factures",
                titre=f"{f.numero_facture} : payé {_pct(f.ecart_accord_pct)} au-dessus du prix d'achat",
                detail="Au moins une ligne est facturée plus cher que le prix d'achat négocié du référentiel.",
                source=source))
        hors = [l.ref_fournisseur_brute or l.designation for l in f.lignes if not l.produit_ref_canonique]
        if hors:
            alertes.append(schemas.AlerteOut(
                id=f"facture-hors-catalogue-{f.numero_facture}", severite="info", module="Factures",
                titre=f"{f.numero_facture} : {len(hors)} ligne{'s' if len(hors) > 1 else ''} hors catalogue",
                detail=f"Non reliée{'s' if len(hors) > 1 else ''} au référentiel : {', '.join(hors)}.", source=source))
    return alertes


def alertes_devis(db: Session, jour: date) -> list[schemas.AlerteOut]:
    """Regroupées : une alerte pour les devis sans réponse (les plus anciens cités), une pour les devis de l'ancien
    suivi dont le statut était vide (impossible de savoir s'ils attendent une réponse : à trier)."""
    sans_reponse, sans_statut = [], []
    for d in db.scalars(select(Devis).where(Devis.statut.in_(STATUTS_EN_ATTENTE)).order_by(Devis.date_emission)):
        if "statut absent" in (d.remarque or ""):
            sans_statut.append(d)
        elif (jour - d.date_emission).days > DELAI_SANS_REPONSE_JOURS:
            sans_reponse.append(d)
    alertes = []
    if sans_reponse:
        cites = ", ".join(f"{d.numero} ({d.client}, {(jour - d.date_emission).days} j)" for d in sans_reponse[:3])
        alertes.append(schemas.AlerteOut(
            id="devis-sans-reponse", severite="moderee", module="Devis",
            titre=f"{len(sans_reponse)} devis sans réponse depuis plus de {DELAI_SANS_REPONSE_JOURS} jours",
            detail=f"Les plus anciens : {cites}. À relancer.", source="Devis envoyés, en attente ou relancés"))
    if sans_statut:
        alertes.append(schemas.AlerteOut(
            id="devis-sans-statut", severite="info", module="Devis",
            titre=f"{len(sans_statut)} devis de l'ancien suivi sans statut",
            detail=f"À trier (signé, perdu, à relancer) : {', '.join(d.numero for d in sans_statut[:6])}"
                   f"{'…' if len(sans_statut) > 6 else '.'}",
            source="Import du tableur SUIVI DEVIS 2026"))
    return alertes


def alertes_planning(db: Session) -> list[schemas.AlerteOut]:
    cumul: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])
    for p in db.scalars(select(PlanningPose).where(PlanningPose.heures_reelles.is_not(None))):
        c = cumul[p.ouvrage]
        c[0], c[1], c[2] = c[0] + 1, c[1] + float(p.heures_prevues or 0), c[2] + float(p.heures_reelles)
    alertes = []
    for ouvrage, (n, prevues, reelles) in sorted(cumul.items()):
        if n < MIN_POSES_DERIVE or not prevues:
            continue
        ecart = (reelles / prevues - 1) * 100
        if ecart >= SEUIL_DERIVE_POSE_PCT:
            alertes.append(schemas.AlerteOut(
                id=f"planning-{ouvrage}", severite="moderee", module="Planning",
                titre=f"{ouvrage} : {_pct(ecart)} d'heures réelles",
                detail=f"{n} poses : {prevues:g} h prévues, {reelles:g} h réelles. Revoir le temps de pose du référentiel.",
                source="Planning des poses 2026"))
    return alertes


def alertes_metier(db: Session, jour: date) -> list[schemas.AlerteOut]:
    return alertes_factures(db) + alertes_devis(db, jour) + alertes_planning(db)
