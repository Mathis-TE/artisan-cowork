"""Choix du taux de TVA à partir des règles du référentiel (feuille Regles_RGE_2026), pour le chiffrage des devis.

Le copilote, lui, répond sur la TVA en interrogeant le graphe (graph/raisonnement.py). Les deux suivent les mêmes
règles du référentiel ; celui-ci sert au moteur de chiffrage, qui travaille sur la base SQL.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..graph.ontologie import CONDITIONS_NON_VERIFIABLES


@dataclass
class DecisionTva:
    """Le taux de TVA retenu, la règle qui le justifie et son explication en clair. `reserves` liste les conditions
    que le logiciel ne peut pas vérifier seul (attestation du client, pose par un artisan RGE…).
    """
    taux: Decimal
    code_regle: str
    explication: str
    reserves: list[str] = field(default_factory=list)


# catégorie du produit -> (code de règle RGE, seuil max)
# Le seuil est lu dans le référentiel quand il existe ; ces codes font le lien catégorie -> règle.
CODE_REGLE_PAR_CATEGORIE = {
    "fenêtres": "RGE-FEN-01",
    "baies": "RGE-BAIE-02",
    "portes": "RGE-PORTE-03",
    "volets": "RGE-VOLET-04",
}


def _code_rge(categorie: str) -> str | None:
    cat = categorie.lower()
    for mot, code in CODE_REGLE_PAR_CATEGORIE.items():
        if cat.startswith(mot):
            return code
    return None


def seuil_numerique(seuil_texte: str) -> tuple[str, Decimal] | None:
    """'<= 1.30 W/m²K' -> ('<=', 1.30) ; 'Delta R > 0.22 m²K/W' -> ('>', 0.22)."""
    import re

    m = re.search(r"(<=|>=|<|>)\s*([0-9]+[.,]?[0-9]*)", seuil_texte)
    if not m:
        return None
    return m.group(1), Decimal(m.group(2).replace(",", "."))


def decider_tva(
    categorie: str,
    valeur_thermique: Decimal | None,
    regles: dict,  # code -> objet Regle
    logement_plus_2ans: bool = True,
    local_pro: bool = False,
) -> DecisionTva:
    """Choisit le taux de TVA d'une ligne, dans cet ordre de priorité :

    1. local professionnel ou logement de moins de 2 ans : 20 % ;
    2. agencement sur mesure : 20 % ;
    3. produit dont la performance thermique respecte le seuil RGE du référentiel : 5,5 % ;
    4. sinon, rénovation standard : 10 %.

    Les seuils sont lus dans les règles du référentiel, jamais écrits dans le code.
    """
    # 1. Local professionnel ou construction neuve (< 2 ans) : TVA 20 %
    if local_pro or not logement_plus_2ans:
        r = regles["TVA-NEUF-AGENC-06"]
        return DecisionTva(Decimal(str(r.taux_tva)), r.code, "Local professionnel ou logement de moins de 2 ans")
    # 2. Agencement sur mesure : 20 %
    if categorie.lower().startswith("agencement"):
        r = regles["TVA-NEUF-AGENC-06"]
        return DecisionTva(Decimal(str(r.taux_tva)), r.code, "Agencement sur mesure")
    # 3. Éligibilité RGE (5,5 %) si la valeur thermique respecte le seuil du référentiel
    code = _code_rge(categorie)
    if code and code in regles and valeur_thermique is not None:
        r = regles[code]
        seuil = seuil_numerique(r.seuil_technique)
        if seuil:
            op, limite = seuil
            ok = {"<=": valeur_thermique <= limite, "<": valeur_thermique < limite,
                  ">=": valeur_thermique >= limite, ">": valeur_thermique > limite}[op]
            if ok:
                reserves = list(CONDITIONS_NON_VERIFIABLES.get(r.code, []))
                return DecisionTva(
                    Decimal(str(r.taux_tva)),
                    r.code,
                    f"Seuil respecté ({r.seuil_technique})",
                    reserves=reserves,
                )
    # 4. Par défaut : rénovation standard, 10 %
    r = regles["TVA-RENO-STD-05"]
    return DecisionTva(Decimal(str(r.taux_tva)), r.code, "Rénovation standard (RGE non applicable ou seuil non respecté)")
