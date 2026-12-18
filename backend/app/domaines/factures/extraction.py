"""Lecture d'une facture fournisseur scannée : texte OCR -> champs structurés (LLM) -> contrôles en Python.

Le LLM ne fait que recopier ce qu'il lit. Le calcul (somme des lignes = total HT) et l'écart avec le prix
d'achat négocié sont vérifiés ici, jamais par le modèle.
"""
from collections.abc import Callable

from pydantic import BaseModel, Field

from ...copilote.alias import ALIAS_NORMALISES, normaliser


class LigneFacture(BaseModel):
    """Une ligne telle que le LLM la lit sur la facture."""
    ref_fournisseur_brute: str = Field(description="Référence telle qu'écrite sur la facture.")
    designation: str = ""
    quantite: int = Field(default=1, description="Quantité facturée.")
    pu_ht: float = Field(description="Prix unitaire HT, en euros (nombre, point décimal).")


class FactureExtraite(BaseModel):
    """Schéma imposé au LLM (sortie structurée) : ce qu'il doit recopier depuis le texte OCR."""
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
    """Adapte un modèle LangChain : il renverra directement un objet FactureExtraite."""
    return chat.with_structured_output(FactureExtraite).invoke


def extraire_facture(texte_ocr: str, appeler: Appelant) -> FactureExtraite:
    """Demande au LLM de structurer le texte OCR d'une facture."""
    return appeler(CONSIGNE.format(texte=texte_ocr))


def ref_catalogue(ref_brute: str, refs: set[str]) -> str | None:
    """Référence du catalogue correspondant à la référence écrite sur la facture (directe, ou par une appellation
    connue), sinon None.
    """
    brute = ref_brute.strip().upper()
    if brute in refs:
        return brute
    canon = ALIAS_NORMALISES.get(normaliser(ref_brute))
    return canon if canon in refs else None


def calcul_juste(f: FactureExtraite) -> bool:
    """Vrai si la somme des lignes retombe sur le total HT, à 5 centimes près (arrondis de la facture)."""
    return not f.lignes or abs(round(sum(l.quantite * l.pu_ht for l in f.lignes), 2) - round(f.total_ht, 2)) < 0.05


def statut_paiement(mention: str) -> str:
    """Statut de paiement déduit de la mention manuscrite : « voir avoir » -> avoir attendu, « payé » ou « réglé »
    -> payée.
    """
    m = (mention or "").lower()
    if "avoir" in m:
        return "avoir_attendu"
    if "pay" in m or "régl" in m or "regl" in m:
        return "payee"
    return "en_attente"
