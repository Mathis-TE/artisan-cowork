"""Planning des poses : prévu contre réalisé par ouvrage, retours SAV, saisie des poses par Bruno."""
from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from ... import schemas
from ...models import PlanningPose
from .depots import DepotPoses


def pose_out(p: PlanningPose) -> dict[str, Any]:
    """Pose au format de l'API, avec l'écart entre heures réelles et prévues."""
    reel = float(p.heures_reelles) if p.heures_reelles is not None else None
    return {"id": p.id, "affaire_id": p.affaire_id, "semaine": p.semaine, "jour": p.jour, "equipe": p.equipe,
            "client_nom": p.client_nom, "adresse": p.adresse, "ouvrage": p.ouvrage,
            "heures_prevues": float(p.heures_prevues or 0), "heures_reelles": reel,
            "ecart_heures": round(reel - float(p.heures_prevues or 0), 2) if reel is not None else None,
            "note_incident": p.note_incident}


class ServicePlanning:
    """Règles du planning : saisie des poses par Bruno et tableau prévu contre réalisé."""
    def __init__(self, db: Session):
        self.db = db
        self.poses = DepotPoses(db)

    def tableau(self) -> dict[str, Any]:
        """Toutes les poses, l'écart d'heures par ouvrage (les plus en dérive d'abord) et un résumé."""
        par_ouvrage: dict[str, dict[str, float]] = defaultdict(
            lambda: {"poses": 0, "prevues": 0.0, "reelles": 0.0, "sav": 0})
        poses, prev_tot, reel_tot, sans_reel, sav = [], 0.0, 0.0, 0, 0
        for p in self.poses.toutes():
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

    def ajouter(self, entree: schemas.PoseIn) -> dict[str, Any]:
        """Ajoute une pose saisie par Bruno."""
        p = PlanningPose()
        self._appliquer(p, entree)
        self.poses.ajouter(p)
        self.db.commit()
        return pose_out(p)

    def modifier(self, id: int, entree: schemas.PoseIn) -> dict[str, Any]:
        """Modifie une pose."""
        p = self.poses.obtenir(id)
        self._appliquer(p, entree)
        self.db.commit()
        return pose_out(p)

    def supprimer(self, id: int) -> None:
        """Supprime une pose."""
        self.poses.supprimer(self.poses.obtenir(id))
        self.db.commit()

    @staticmethod
    def _appliquer(p: PlanningPose, entree: schemas.PoseIn) -> None:
        for champ, valeur in entree.model_dump().items():
            if champ in ("heures_prevues", "heures_reelles"):
                valeur = Decimal(str(valeur)) if valeur is not None else None
            setattr(p, champ, valeur.strip() if isinstance(valeur, str) else valeur)
