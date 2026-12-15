"""Notation du banc d'essai (sans LLM)."""
import json
from datetime import date

import pytest

from app.copilote.evaluer import QUESTIONS, Resultat, rapport, satisfait, tableur_en_texte


@pytest.mark.parametrize("texte,groupes,attendu", [
    ("TVA à 5.5 % (RGE-BAIE-02)", [["5,5%"]], True),
    ("TVA à 5,5 %", [["5,5%"]], True),
    ("Prix : 1 680 € HT", [["1680"]], True),
    ("TVA à 10 %", [["5,5%"]], False),
    ("K-Line 8 %, Deceuninck 5 %", [["k-line"], ["8%"], ["deceuninck"], ["5%"]], True),
    ("K-Line 8 %", [["k-line"], ["deceuninck"]], False),
    ("n'importe quoi", [], True),
    ("Règle RGE\u2011BAIE\u201102", [["rge-baie-02"]], True),
    ("expiré le 30 / 06 / 2026", [["30/06/2026"]], True),
])
def test_satisfait(texte, groupes, attendu):
    assert satisfait(texte, groupes) is attendu


def test_dix_questions_bien_formees():
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    assert len(questions) == 10
    for q in questions:
        assert q["question"] and q["piege"] and q["attendu"]


def test_tableur_contient_les_trois_onglets():
    t = tableur_en_texte()
    for onglet in ("Grille_Tarifs_Fournisseurs", "Regles_RGE_2026", "Accords_Fournisseurs"):
        assert f"## Onglet {onglet}" in t
    assert "RGE-VOLET-04" in t


def test_rapport():
    q = {"question": "Q ?", "piege": "p", "attendu": [["x"]], "sources": [["y"]]}
    bon, mauvais = Resultat("x y", True, True, 1.0, ["regle_tva"]), Resultat("z", False, False, 2.0, [])
    texte = rapport([q], [{"tableur": mauvais, "graphe": bon}], "m", date(2026, 12, 15))
    assert "| Tableur collé dans le prompt | 0/1 | 0/1 |" in texte
    assert "| Copilote branché au graphe | 1/1 | 1/1 |" in texte
    assert "outils : regle_tva" in texte
