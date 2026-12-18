"""Sources d'alertes, toutes calculées depuis la base à la demande.

Rien n'est figé : chaque alerte disparaît quand sa cause est réglée (avoir reçu, devis signé, temps de pose revu).
Pour ajouter une alerte : une nouvelle sous-classe de SourceAlertes, déclarée dans dependances.service_alertes.
"""
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from ...engine.alerts import alerte_accord
from ...schemas import AlerteOut
from ..devis.depots import DepotDevis
from ..factures.depots import DepotFactures
from ..planning.depots import DepotPoses
from ..referentiel.depots import DepotAccords


def pct(x: float) -> str:
    """Pourcentage signé à la française : 12.34 -> « +12,3 % »."""
    return f"{x:+.1f} %".replace(".", ",")


class SourceAlertes(ABC):
    """Une famille d'alertes. Une sous-classe implémente `alertes(jour)`, calculée depuis la base à chaque appel."""
    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def alertes(self, jour: date) -> list[AlerteOut]:
        ...


class AlertesAccords(SourceAlertes):
    """Accords fournisseurs expirés ou proches de l'échéance (paliers de engine.alerts)."""

    def alertes(self, jour: date) -> list[AlerteOut]:
        alertes = []
        for a in DepotAccords(self.db).tous():
            info = alerte_accord(a, jour)
            if info:
                alertes.append(AlerteOut(
                    id=f"accord-{a.id}", severite=info["severite"], module="Partenariats", titre=info["titre"],
                    detail=f"Palier {info['palier']} — fin d'accord le {a.date_fin}" if a.date_fin
                    else "Date de fin manquante",
                    source=f"Référentiel · Accords_Fournisseurs · {a.fournisseur.nom}"))
        return alertes


class AlertesAttestations(SourceAlertes):
    """TVA réduite appliquée sans attestation du client."""

    STATUTS = ("signe", "envoye", "en_attente", "relance")

    def alertes(self, jour: date) -> list[AlerteOut]:
        return [AlerteOut(
            id=f"attestation-{d.numero}", severite="critique" if d.statut == "signe" else "moderee",
            module="Devis", titre=f"{d.numero} : attestation de TVA non reçue",
            detail="TVA réduite appliquée sans attestation du client.", source=f"Devis {d.numero}")
            for d in DepotDevis(self.db).lister() if d.attestation_tva in ("a_fournir", "non_fournie")
            and d.statut in self.STATUTS]


class AlertesDevisEnAttente(SourceAlertes):
    """Regroupées : une alerte pour les devis sans réponse (les plus anciens cités), une pour les devis de l'ancien
    suivi dont le statut était vide (impossible de savoir s'ils attendent une réponse : à trier)."""

    DELAI_JOURS = 15
    STATUTS = ("envoye", "en_attente", "relance")

    def alertes(self, jour: date) -> list[AlerteOut]:
        sans_reponse, sans_statut = [], []
        for d in DepotDevis(self.db).aux_statuts(self.STATUTS):
            if "statut absent" in (d.remarque or ""):
                sans_statut.append(d)
            elif (jour - d.date_emission).days > self.DELAI_JOURS:
                sans_reponse.append(d)
        alertes = []
        if sans_reponse:
            cites = ", ".join(f"{d.numero} ({d.client}, {(jour - d.date_emission).days} j)" for d in sans_reponse[:3])
            alertes.append(AlerteOut(
                id="devis-sans-reponse", severite="moderee", module="Devis",
                titre=f"{len(sans_reponse)} devis sans réponse depuis plus de {self.DELAI_JOURS} jours",
                detail=f"Les plus anciens : {cites}. À relancer.", source="Devis envoyés, en attente ou relancés"))
        if sans_statut:
            alertes.append(AlerteOut(
                id="devis-sans-statut", severite="info", module="Devis",
                titre=f"{len(sans_statut)} devis de l'ancien suivi sans statut",
                detail=f"À trier (signé, refusé, à relancer) : {', '.join(d.numero for d in sans_statut[:6])}"
                       f"{'…' if len(sans_statut) > 6 else '.'}",
                source="Import du tableur SUIVI DEVIS 2026"))
        return alertes


class AlertesFactures(SourceAlertes):
    """Factures scannées : totaux faux, avoir attendu, prix au-dessus du négocié, lignes hors catalogue."""

    SEUIL_ECART_PCT = 5.0

    def alertes(self, jour: date) -> list[AlerteOut]:
        alertes = []
        for f in DepotFactures(self.db).toutes():
            source = f"Facture scannée {f.numero_facture} · {f.fournisseur_nom}"
            if not f.calcul_juste:
                alertes.append(AlerteOut(
                    id=f"facture-calcul-{f.numero_facture}", severite="critique", module="Factures",
                    titre=f"{f.numero_facture} : totaux incohérents",
                    detail="Le total ne correspond pas à la somme des lignes : facture pas passée en comptabilité.",
                    source=source))
            if f.statut_paiement == "avoir_attendu":
                alertes.append(AlerteOut(
                    id=f"facture-avoir-{f.numero_facture}", severite="moderee", module="Factures",
                    titre=f"{f.numero_facture} : avoir attendu de {f.fournisseur_nom}",
                    detail=f"Mention manuscrite « {f.mention_manuscrite} » : relancer le fournisseur.", source=source))
            if f.ecart_accord_pct is not None and f.ecart_accord_pct > self.SEUIL_ECART_PCT:
                alertes.append(AlerteOut(
                    id=f"facture-ecart-{f.numero_facture}", severite="moderee", module="Factures",
                    titre=f"{f.numero_facture} : payé {pct(f.ecart_accord_pct)} au-dessus du prix d'achat",
                    detail="Au moins une ligne est facturée plus cher que le prix d'achat négocié du référentiel.",
                    source=source))
            hors = [l.ref_fournisseur_brute or l.designation for l in f.lignes if not l.produit_ref_canonique]
            if hors:
                s = "s" if len(hors) > 1 else ""
                alertes.append(AlerteOut(
                    id=f"facture-hors-catalogue-{f.numero_facture}", severite="info", module="Factures",
                    titre=f"{f.numero_facture} : {len(hors)} ligne{s} hors catalogue",
                    detail=f"Non reliée{s} au référentiel : {', '.join(hors)}.", source=source))
        return alertes


class AlertesPlanning(SourceAlertes):
    """Ouvrages dont les poses réelles dépassent régulièrement le temps prévu."""

    SEUIL_DERIVE_PCT = 10.0
    MIN_POSES = 3

    def alertes(self, jour: date) -> list[AlerteOut]:
        cumul: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])
        for p in DepotPoses(self.db).terminees():
            c = cumul[p.ouvrage]
            c[0], c[1], c[2] = c[0] + 1, c[1] + float(p.heures_prevues or 0), c[2] + float(p.heures_reelles)
        alertes = []
        for ouvrage, (n, prevues, reelles) in sorted(cumul.items()):
            if n < self.MIN_POSES or not prevues:
                continue
            ecart = (reelles / prevues - 1) * 100
            if ecart >= self.SEUIL_DERIVE_PCT:
                alertes.append(AlerteOut(
                    id=f"planning-{ouvrage}", severite="moderee", module="Planning",
                    titre=f"{ouvrage} : {pct(ecart)} d'heures réelles",
                    detail=f"{n} poses : {prevues:g} h prévues, {reelles:g} h réelles. "
                           "Revoir le temps de pose du référentiel.",
                    source="Planning des poses 2026"))
        return alertes
