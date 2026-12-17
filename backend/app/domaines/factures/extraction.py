"""Lecture d'une facture fournisseur scannée : texte OCR -> champs structurés (LLM) -> contrôles en Python.

Le LLM ne fait que recopier ce qu'il lit. Le calcul (somme des lignes = total HT) et l'écart avec le prix
d'achat négocié sont vérifiés ici, jamais par le modèle.
"""
from collections.abc import Callable

from pydantic import BaseModel, Field

from ...copilote.alias import ALIAS_NORMALISES, normaliser


class LigneFacture(BaseModel):
    ref_fournisseur_brute: str = Field(description="Référence telle qu'écrite sur la facture.")
    designation: str = ""
    quantite: int = Field(default=1, description="Quantité facturée.")
    pu_ht: float = Field(description="Prix unitaire HT, en euros (nombre, point décimal).")


class FactureExtraite(BaseModel):
    fournisseur: str = Field(description="Nom du fournisseur en tête de facture.")
    numero_facture: str = Field(description="Numéro de facture, ex. FA4288.")
    date_facture: str = Field(default="", description="Date de la facture au format JJ/MM/AAAA.")
    lignes: list[LigneFacture]
    total_ht: float
    tva: float = 0
    total_ttc: float = 0
    mention_manuscrite: str = Field(default="", description="Mention ajoutée à la main (payé, voir avoir…), vide sinon.")


Appelant = Callable[[str], FactureExtraite]

CONSIGNE = """Voici le texte lu (OCR) sur une facture fournisseur reçue par Bruno, menuisier.
Recopie les champs demandés, sans rien inventer ni recalculer. Les montants sont des nombres (point décimal).

Texte de la facture :
{texte}
"""


def appelant_facture(chat) -> Appelant:
    return chat.with_structured_output(FactureExtraite).invoke


def extraire_facture(texte_ocr: str, appeler: Appelant) -> FactureExtraite:
    return appeler(CONSIGNE.format(texte=texte_ocr))


def ref_catalogue(ref_brute: str, refs: set[str]) -> str | None:
    brute = ref_brute.strip().upper()
    if brute in refs:
        return brute
    canon = ALIAS_NORMALISES.get(normaliser(ref_brute))
    return canon if canon in refs else None


def calcul_juste(f: FactureExtraite) -> bool:
    return not f.lignes or abs(round(sum(l.quantite * l.pu_ht for l in f.lignes), 2) - round(f.total_ht, 2)) < 0.05


def statut_paiement(mention: str) -> str:
    m = (mention or "").lower()
    if "avoir" in m:
        return "avoir_attendu"
    if "pay" in m or "régl" in m or "regl" in m:
        return "payee"
    return "en_attente"
