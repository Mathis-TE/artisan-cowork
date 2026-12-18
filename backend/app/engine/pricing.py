"""Moteur de calcul DÉTERMINISTE (CDCF §5.1 : aucun calcul financier confié au LLM).

Tous les montants sont en Decimal, arrondis au centime (demi supérieur).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
MARGE_HISTORIQUE_BRUNO_PCT = Decimal("38")
COEF_MARGE_HISTORIQUE_BRUNO = Decimal("1") / Decimal("0.62")


def arrondi(x) -> Decimal:
    """Arrondi au centime, demi supérieur (0,005 -> 0,01), comme sur un devis papier."""
    return Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class ProduitCalc:
    """Les données d'un produit dont le calcul a besoin, détachées de la base."""
    ref: str
    prix_achat_ht: Decimal
    coef_marge: Decimal
    temps_pose_h: Decimal
    taux_horaire_pose: Decimal


@dataclass
class LigneCalculee:
    """Une ligne chiffrée. Les quatre derniers champs servent à Bruno pour juger sa marge : prix d'achat après
    remise, coefficient appliqué, prix qu'il aurait fait avec sa marge historique de 38 %, et marge réelle
    obtenue.
    """
    ref: str
    quantite: int
    pu_vente_ht: Decimal
    total_fourniture_ht: Decimal
    heures_base: Decimal
    heures_totales: Decimal
    total_pose_ht: Decimal
    taux_tva: Decimal
    code_regle_tva: str
    majorations: list[str] = field(default_factory=list)
    prix_achat_net_ht: Decimal = Decimal("0")
    coef_marge_applique: Decimal = Decimal("1")
    pu_vente_bruno_ht: Decimal = Decimal("0")
    taux_marge_reelle_pct: Decimal = Decimal("0")


def calculer_ligne(
    p: ProduitCalc,
    quantite: int,
    majorations_pct: dict[str, Decimal],
    taux_tva: Decimal,
    code_regle_tva: str,
    remise_fournisseur_pct: Decimal = Decimal("0"),
    coef_marge_manuel: Decimal | None = None,
) -> LigneCalculee:
    """PU vente = achat brut x coef (remise fournisseur améliore la marge réelle).

    Pose = temps x quantité x (1 + somme des majorations) x taux horaire.
    """
    remise = Decimal(str(remise_fournisseur_pct))
    prix_achat_net_ht = arrondi(p.prix_achat_ht * (Decimal("1") - remise / Decimal("100")))
    coef_applique = Decimal(str(coef_marge_manuel)) if coef_marge_manuel is not None else p.coef_marge
    pu_vente = arrondi(p.prix_achat_ht * coef_applique)
    pu_vente_bruno_ht = arrondi(p.prix_achat_ht * COEF_MARGE_HISTORIQUE_BRUNO)
    taux_marge_reelle_pct = (
        arrondi(((pu_vente - prix_achat_net_ht) / pu_vente) * Decimal("100"))
        if pu_vente > 0
        else Decimal("0")
    )
    heures_base = p.temps_pose_h * quantite
    somme_maj = sum(majorations_pct.values(), Decimal(0))
    heures_totales = heures_base * (1 + somme_maj / 100)
    return LigneCalculee(
        ref=p.ref,
        quantite=quantite,
        pu_vente_ht=pu_vente,
        total_fourniture_ht=arrondi(pu_vente * quantite),
        heures_base=heures_base,
        heures_totales=heures_totales,
        total_pose_ht=arrondi(heures_totales * p.taux_horaire_pose),
        taux_tva=taux_tva,
        code_regle_tva=code_regle_tva,
        majorations=sorted(majorations_pct),
        prix_achat_net_ht=prix_achat_net_ht,
        coef_marge_applique=coef_applique,
        pu_vente_bruno_ht=pu_vente_bruno_ht,
        taux_marge_reelle_pct=taux_marge_reelle_pct,
    )


def totaux(lignes: list[LigneCalculee]) -> dict:
    """Ventile le HT par taux de TVA puis calcule la TVA et le TTC."""
    par_taux: dict[Decimal, Decimal] = {}
    for l in lignes:
        ht = l.total_fourniture_ht + l.total_pose_ht
        par_taux[l.taux_tva] = arrondi(par_taux.get(l.taux_tva, Decimal(0)) + ht)
    total_ht = arrondi(sum(par_taux.values(), Decimal(0)))
    tva = [
        {"taux": taux, "base": base, "montant": arrondi(base * taux / 100)}
        for taux, base in sorted(par_taux.items())
    ]
    total_tva = arrondi(sum((t["montant"] for t in tva), Decimal(0)))
    return {
        "fourniture_ht": arrondi(sum((l.total_fourniture_ht for l in lignes), Decimal(0))),
        "pose_ht": arrondi(sum((l.total_pose_ht for l in lignes), Decimal(0))),
        "heures": sum((l.heures_totales for l in lignes), Decimal(0)),
        "total_ht": total_ht,
        "tva": tva,
        "total_ttc": arrondi(total_ht + total_tva),
    }
