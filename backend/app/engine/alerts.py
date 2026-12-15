"""Alertes sur les accords fournisseurs : paliers J-60 / J-30 / J-7 + accords expirés (CDCF module 3)."""
from datetime import date


def alerte_accord(accord, aujourdhui: date) -> dict | None:
    if accord.fournisseur.interne:
        return None
    if accord.date_fin is None:
        return {"severite": "info", "palier": "sans_date", "jours_restants": None,
                "titre": f"{accord.fournisseur.nom} : accord sans date de fin"}
    jours = (accord.date_fin - aujourdhui).days
    if jours < 0 or not accord.accord_actif:
        return {"severite": "critique", "palier": "expire", "jours_restants": jours,
                "titre": f"{accord.fournisseur.nom} : accord expiré, remise non applicable"}
    if jours <= 7:
        palier, sev = "J-7", "critique"
    elif jours <= 30:
        palier, sev = "J-30", "moderee"
    elif jours <= 60:
        palier, sev = "J-60", "info"
    else:
        return None
    return {"severite": sev, "palier": palier, "jours_restants": jours,
            "titre": f"{accord.fournisseur.nom} : accord expire dans {jours} jours"}


def accord_en_vigueur(accord, aujourdhui: date) -> bool:
    return bool(accord.accord_actif and accord.date_fin and accord.date_fin >= aujourdhui)
