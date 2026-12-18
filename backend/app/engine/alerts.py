"""Alertes sur les accords fournisseurs : paliers J-60 / J-30 / J-7 + accords expirés (CDCF module 3)."""
from datetime import date


def alerte_accord(accord, aujourdhui: date) -> dict | None:
    """L'alerte à afficher pour un accord fournisseur, ou None s'il n'y a rien à signaler.

    Paliers : J-60 (info), J-30 (modérée), J-7 (critique), puis « expiré » (critique, la remise ne s'applique
    plus). Un fournisseur interne (fabrication de l'atelier) n'a pas d'accord : jamais d'alerte.
    """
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
    """Vrai si l'accord est actif et pas encore échu à cette date : seule une remise en vigueur est appliquée au
    prix d'achat.
    """
    return bool(accord.accord_actif and accord.date_fin and accord.date_fin >= aujourdhui)
