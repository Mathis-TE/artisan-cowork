"""Synthèse comptable de l'atelier, calculée à partir des écritures (export du cabinet et factures scannées)."""
from collections import defaultdict
from typing import Any

from sqlalchemy.orm import Session

from ...imports.metier import importer_csv_compta
from ...socle.erreurs import FichierRefuse
from ..planning.depots import DepotPoses
from .depots import DepotMouvements

MOIS_FR = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
TAUX_HORAIRE_MO_REEL = 55.0  # coût horaire de la main-d'œuvre de l'atelier (€ HT/h)


class ServiceComptabilite:
    """Calcule la synthèse comptable et importe l'export du cabinet."""
    def __init__(self, db: Session):
        self.db = db
        self.mouvements = DepotMouvements(db)
        self.poses = DepotPoses(db)

    def synthese(self) -> dict[str, Any]:
        """Série mensuelle (facturé, encaissé, achats), TVA collectée et déductible, marge réelle par chantier."""
        mouvements = self.mouvements.tous()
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
        serie = [{"mois": MOIS_FR[i - 1], "mois_num": i, **{k: round(v, 2) for k, v in mois[i].items()}}
                 for i in range(1, 13)]
        facture, encaisse, achats = (round(sum(x[k] for x in serie), 2) for k in ("facture", "encaisse", "achats"))
        return {"serie_mensuelle": serie, "nb_mouvements": len(mouvements),
                "marges_chantiers": self._marges(ca_client, achats, facture),
                "totaux": {"facture_ht": facture, "encaisse_ht": encaisse, "achats_ht": achats,
                           "reste_a_encaisser": round(max(0.0, facture - encaisse), 2)},
                "tva_collectee": round(tva_collectee, 2), "tva_deductible": round(tva_deductible, 2),
                "solde_tva": round(tva_collectee - tva_deductible, 2)}

    def _marges(self, ca_client: dict[str, float], achats: float, facture: float) -> list[dict[str, Any]]:
        """Marge réelle par client : CA facturé - achats (au prorata global) - heures réellement posées."""
        # Les achats ne sont pas rattachés à un chantier dans l'export : on applique à chaque client la part des achats
        # dans le CA de l'année (45 % sans données), bornée entre 25 et 70 % pour qu'une année atypique ne fausse pas tout.
        ratio_achats = min(max(achats / facture if facture else 0.45, 0.25), 0.70)
        heures: dict[str, float] = defaultdict(float)
        prevues: dict[str, float] = defaultdict(float)
        for p in self.poses.toutes():
            client = p.client_nom.strip()
            if client:
                prevues[client] += float(p.heures_prevues or 0)
                heures[client] += float(p.heures_reelles if p.heures_reelles is not None else p.heures_prevues or 0)
        marges = []
        for client, ca in sorted(ca_client.items(), key=lambda x: -x[1]):
            achats_client = round(ca * ratio_achats, 2)
            mo = round(heures.get(client, 0.0) * TAUX_HORAIRE_MO_REEL, 2)
            marge = round(ca - achats_client - mo, 2)
            marges.append({"client": client, "ca_facture_ht": round(ca, 2), "cout_achats": achats_client,
                           "heures_prevues": round(prevues.get(client, 0.0), 2),
                           "heures_reelles": round(heures.get(client, 0.0), 2),
                           "cout_mo_reelle": mo, "marge_reelle_ht": marge,
                           "taux_marge_pct": round(marge / ca * 100, 1) if ca else 0.0})
        return marges

    def importer_csv(self, contenu: bytes, nom: str) -> dict[str, Any]:
        """Export du cabinet comptable. Les écritures déjà présentes sont ignorées."""
        if not contenu:
            raise FichierRefuse("Fichier CSV vide.", 400)
        return {"import": importer_csv_compta(self.db, contenu, nom), "synthese": self.synthese()}
