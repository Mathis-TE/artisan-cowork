"""Banc d'essai du kit : 10 questions de Bruno, le tableur collé dans un prompt contre le copilote branché au graphe.

    LLM_FOURNISSEUR=huggingface HF_TOKEN=… NEO4J_URI=bolt://localhost:7687 python -m app.copilote.evaluer --sortie ../docs/evaluation_copilote.md

Même modèle dans les deux modes. Chaque réponse est notée automatiquement :
- juste  : chaque groupe de `attendu` a au moins une variante présente dans la réponse ;
- source : chaque groupe de `sources` est cité dans le texte de la réponse (ce que Bruno lit).
La notation par mots-clés est grossière : les réponses complètes sont dans le rapport, pour relecture humaine.
"""
import argparse
import json
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from openpyxl import load_workbook

from ..graph.connexion import creer_driver
from ..imports.referentiel import chemin_referentiel
from .agent import repondre
from .llm import creer_chat, fournisseur, nom_modele, schema_graphe
from .outils import Outils, outils_langchain

QUESTIONS = Path(__file__).with_name("questions_bruno.json")

PROMPT_TABLEUR = """Tu es le copilote des Ateliers Michel, une menuiserie RGE près d'Angers. Tu réponds à Bruno, \
qui chiffre les devis. Voici son référentiel complet (export de son classeur Excel, un onglet par bloc).

{tableur}

Réponds en français, brièvement, en citant le code de la règle utilisée. Date du jour : {aujourdhui}."""


def normaliser(texte: str) -> str:
    """Texte comparable pour la notation : minuscules, sans accents, espaces simplifiés."""
    t = re.sub("[\u202f\xa0]", " ", texte.lower())  # espaces insécables -> espace
    t = re.sub("[\u2010\u2011\u2012\u2013\u2212]", "-", t)  # tirets typographiques (RGE\u2011BAIE) -> tiret simple
    t = re.sub(r"(?<=\d) */ *(?=\d)", "/", t)  # 30 / 06 / 2026 -> 30/06/2026
    t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)  # 1 680 -> 1680
    t = re.sub(r"(?<=\d)\.(?=\d)", ",", t)  # 5.5 -> 5,5
    t = re.sub(r"(?<=\d) +%", "%", t)  # 5,5 % -> 5,5%
    return t


def satisfait(texte: str, groupes: list[list[str]]) -> bool:
    """Vrai si chaque groupe de variantes attendues a au moins une variante dans le texte."""
    t = normaliser(texte)
    return all(any(normaliser(v) in t for v in groupe) for groupe in groupes)


def tableur_en_texte() -> str:
    """Le référentiel Excel recopié en texte, pour le mode « tableur collé dans le prompt »."""
    wb = load_workbook(chemin_referentiel(), read_only=True, data_only=True)
    blocs = []
    for ws in wb:
        lignes = [";".join("" if v is None else str(v) for v in r) for r in ws.iter_rows(values_only=True) if any(r)]
        blocs.append(f"## Onglet {ws.title}\n" + "\n".join(lignes))
    return "\n\n".join(blocs)


def _avec_relances(appel, attente=20, essais=6):
    """En cas de limite de débit (Hugging Face), on attend et on relance."""
    from openai import RateLimitError

    for i in range(essais):
        try:
            return appel()
        except RateLimitError:
            if i == essais - 1:
                raise
            print(f"    quota atteint, pause de {attente} s…", file=sys.stderr)
            time.sleep(attente)


@dataclass
class Resultat:
    """Résultat d'une question dans un mode : réponse, notes juste/source, durée, outils appelés."""
    reponse: str
    juste: bool
    source: bool
    secondes: float
    outils: list[str]
    alertes: list[str] = field(default_factory=list)


def _noter(q: dict, texte: str, debut: float, outils: list[str]) -> Resultat:
    return Resultat(texte, satisfait(texte, q["attendu"]), satisfait(texte, q["sources"]),
                    round(time.monotonic() - debut, 1), outils)


def mode_tableur(chat, q: dict, aujourdhui: date, tableur: str) -> Resultat:
    """Réponse du LLM avec le tableur entier dans le prompt, sans outils : la méthode à battre."""
    debut = time.monotonic()
    systeme = PROMPT_TABLEUR.format(tableur=tableur, aujourdhui=aujourdhui.isoformat())
    r = _avec_relances(lambda: chat.invoke([SystemMessage(systeme), HumanMessage(q["question"])]))
    return _noter(q, r.content if isinstance(r.content, str) else r.text, debut, [])


def mode_graphe(chat, q: dict, aujourdhui: date, driver, schema: str | None) -> Resultat:
    """Réponse du copilote branché au graphe, avec ses outils."""
    debut = time.monotonic()
    executeur = Outils(driver, aujourdhui)
    r = _avec_relances(lambda: repondre(q["question"], chat, outils_langchain(executeur, schema), executeur,
                                        aujourdhui=aujourdhui))
    res = _noter(q, r.reponse, debut, [o.nom for o in r.outils])
    res.alertes = r.alertes
    return res


def _cellule(r: Resultat) -> str:
    return f"{'✅' if r.juste else '❌'} juste · {'✅' if r.source else '❌'} source"


def rapport(questions: list[dict], resultats: list[dict], modele: str, aujourdhui: date) -> str:
    """Rapport Markdown du banc d'essai : tableau comparatif des deux modes, puis chaque réponse en entier."""
    def total(mode, critere):
        return sum(getattr(r[mode], critere) for r in resultats)

    n = len(questions)
    n_sources = sum(1 for q in questions if q["sources"])
    lignes = [
        "# Évaluation du copilote : tableur dans le prompt contre graphe",
        "",
        f"Modèle : `{modele}` ({fournisseur()}, via LangChain) · date simulée : {aujourdhui.isoformat()} · généré par "
        "`python -m app.copilote.evaluer`.",
        "",
        "| Mode | Réponses justes | Règle citée |",
        "| :--- | ---: | ---: |",
        f"| Tableur collé dans le prompt | {total('tableur', 'juste')}/{n} | {total('tableur', 'source')}/{n} |",
        f"| Copilote branché au graphe | {total('graphe', 'juste')}/{n} | {total('graphe', 'source')}/{n} |",
        "",
        f"La colonne « Règle citée » compte aussi les {n - n_sources} question(s) sans source attendue "
        "(comptées comme citées).",
        "",
        "| # | Question | Piège | Tableur | Graphe |",
        "| ---: | :--- | :--- | :--- | :--- |",
    ]
    for i, (q, r) in enumerate(zip(questions, resultats), 1):
        lignes.append(f"| {i} | {q['question']} | {q['piege']} | {_cellule(r['tableur'])} | {_cellule(r['graphe'])} |")
    lignes += ["", "## Réponses complètes", ""]
    for i, (q, r) in enumerate(zip(questions, resultats), 1):
        lignes += [f"### {i}. {q['question']}", ""]
        for mode, titre in (("tableur", "Tableur dans le prompt"), ("graphe", "Copilote + graphe")):
            res = r[mode]
            outils = f" · outils : {', '.join(res.outils)}" if res.outils else ""
            lignes += [f"**{titre}** ({_cellule(res)} · {res.secondes} s{outils})", "",
                       "> " + res.reponse.strip().replace("\n", "\n> "), ""]
            lignes += [f"⚠️ Garde-fou : {a}" for a in res.alertes] + ([""] if res.alertes else [])
    return "\n".join(lignes) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Commande en ligne du banc d'essai (voir l'en-tête du module)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sortie", type=Path, help="fichier Markdown du rapport (sinon : sortie standard)")
    parser.add_argument("--aujourdhui", type=date.fromisoformat, default=date(2026, 12, 15))
    parser.add_argument("--questions", type=int, help="ne passer que les N premières questions")
    args = parser.parse_args(argv)

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))[: args.questions]
    chat = creer_chat()
    schema = schema_graphe()
    tableur = tableur_en_texte()
    resultats = []
    with creer_driver() as driver:
        for i, q in enumerate(questions, 1):
            print(f"[{i}/{len(questions)}] {q['question']}", file=sys.stderr)
            resultats.append({"tableur": mode_tableur(chat, q, args.aujourdhui, tableur),
                              "graphe": mode_graphe(chat, q, args.aujourdhui, driver, schema)})
    texte = rapport(questions, resultats, nom_modele(chat), args.aujourdhui)
    if args.sortie:
        args.sortie.write_text(texte, encoding="utf-8")
        print(f"Rapport écrit dans {args.sortie}", file=sys.stderr)
    else:
        print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())
