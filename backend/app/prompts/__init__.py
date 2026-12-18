"""Prompts envoyés aux LLM, rangés à part du code : un fichier .txt par prompt.

Les accolades {nom} sont des champs remplis par le code avec str.format (date du jour, catalogue, texte lu…) ;
une accolade littérale s'écrit donc doublée : {{ ou }}. Modifier un prompt ne demande pas de toucher au Python.
"""
from functools import cache
from pathlib import Path

DOSSIER = Path(__file__).parent


@cache
def charger(nom: str) -> str:
    """Texte du prompt `nom` (fichier `nom`.txt de ce dossier), sans les sauts de ligne de début et de fin."""
    return (DOSSIER / f"{nom}.txt").read_text(encoding="utf-8").strip("\n")
