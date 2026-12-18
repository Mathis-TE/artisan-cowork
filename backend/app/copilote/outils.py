"""Les outils du copilote : chacun interroge le graphe Neo4j et rend ses sources.

- `Outils` exécute les requêtes (sans LLM) : il sert aux routes REST /api/graphe et aux outils LangChain.
- `outils_langchain` les présente au LLM comme outils LangChain. Le LLM reçoit une version compacte du résultat ;
  le résultat complet, avec ses sources, reste attaché au message (artifact) pour que le serveur les récolte.

Le LLM ne voit jamais l'Excel ni le graphe entier : seulement ce que ces outils lui renvoient.
"""
import json
import re
from datetime import date
from typing import Literal

from langchain_core.tools import BaseTool, StructuredTool
from neo4j import Driver, Query
from pydantic import BaseModel, Field

from ..graph import raisonnement
from ..graph.ontologie import CONTEXTES, CONTRAINTES

MAX_LIGNES_CYPHER = 50
_PROCEDURES_INTERDITES = re.compile(r"\bCALL\s+(dbms|apoc|gds|db\.create|db\.index|db\.clear)", re.IGNORECASE)


def _codes(valeurs, autorises: dict, quoi: str) -> set[str]:
    if not isinstance(valeurs, list):
        raise ValueError(f"{quoi} doit être une liste")
    inconnus = [v for v in valeurs if v not in autorises]
    if inconnus:
        raise ValueError(f"{quoi} inconnus : {inconnus}. Valeurs possibles : {list(autorises)}")
    return set(valeurs)


def _json_simple(valeur):
    """Convertit les types Neo4j (dates, nœuds…) en valeurs JSON."""
    return json.loads(json.dumps(valeur, ensure_ascii=False, default=str))


class Outils:
    """Exécute les outils du copilote sur le graphe, sans LLM. Chaque résultat porte ses `sources`, que le serveur
    récolte pour les afficher sous la réponse.
    """
    def __init__(self, driver: Driver, aujourdhui: date):
        self.driver = driver
        self.aujourdhui = aujourdhui

    def codes_regles(self) -> set[str]:
        """Codes des règles du graphe : sert à repérer une règle inventée par le LLM."""
        records, _, _ = self.driver.execute_query("MATCH (r:Regle) RETURN collect(r.code) AS codes")
        return set(records[0]["codes"])

    def requete_cypher(self, cypher: str) -> dict:
        """Exécute une requête écrite par le LLM, après avoir vérifié qu'elle ne fait que lire."""
        texte = cypher.strip().rstrip(";").strip()
        if not texte or ";" in texte:
            raise ValueError("Une seule requête Cypher, sans point-virgule.")
        if _PROCEDURES_INTERDITES.search(texte):
            raise ValueError("Procédure interdite : seules les lectures du graphe sont permises.")
        # EXPLAIN analyse la requête sans l'exécuter ; Neo4j indique si elle lit ('r') ou écrit ('w', 'rw', 's').
        _, resume, _ = self.driver.execute_query(f"EXPLAIN {texte}")
        if resume.query_type != "r":
            raise ValueError("Requête refusée : elle modifierait le graphe. Seules les lectures sont permises.")
        records, _, _ = self.driver.execute_query(Query(texte, timeout=5.0))
        lignes = [r.data() for r in records[:MAX_LIGNES_CYPHER]]
        resultat = {"lignes": _json_simple(lignes), "tronque": len(records) > MAX_LIGNES_CYPHER,
                    "sources": [f"Graphe Neo4j · requête Cypher en lecture : {texte}"]}
        if not lignes:
            resultat["message"] = ("Aucune ligne. Avant de conclure qu'il n'y a rien, vérifie la requête : chemins "
                                   "du schéma, valeurs exactes (noms de fournisseurs, codes).")
        return resultat

    def executer(self, nom: str, arguments: dict) -> dict:
        """Résultat sérialisable en JSON, toujours avec une clé `sources`. Lève une exception si l'appel est invalide."""
        try:
            return self._executer(nom, arguments)
        except KeyError as e:
            message = str(e.args[0]) if e.args else str(e)
            if not message.startswith("Produit inconnu"):
                raise
            # Un petit modèle invente volontiers une référence (« KL-DRESSING-01 ») puis abandonne : l'erreur
            # lui donne de quoi se corriger tout de suite, sans dépendre de sa bonne volonté.
            produits = "; ".join(f"{p['ref']} = {p['designation']}" for p in raisonnement.catalogue(self.driver))
            raise KeyError(f"{message}. N'invente pas de référence : choisis celle qui correspond dans le "
                           f"catalogue et rappelle l'outil. Catalogue : {produits}") from e

    def _executer(self, nom: str, arguments: dict) -> dict:
        d = self.driver
        if nom == "catalogue":
            return {"produits": raisonnement.catalogue(d),
                    "sources": ["2-Referentiels-Ateliers-Michel.xlsx › Grille_Tarifs_Fournisseurs"]}
        if nom == "fiche_produit":
            return _json_simple(raisonnement.fiche_produit(d, arguments["ref"], self.aujourdhui))
        if nom == "regle_tva":
            contextes = _codes(arguments.get("contextes", []), CONTEXTES, "contextes")
            decision = raisonnement.regle_tva(d, arguments["ref"], contextes)
            if decision is None:
                return self._tva_sans_contexte(arguments["ref"])
            return {"code": decision.code, "taux_tva": decision.taux_tva,
                    "mention_obligatoire": decision.mention_obligatoire,
                    "justification": decision.justification, "sources": decision.sources}
        if nom == "majorations":
            contraintes = _codes(arguments.get("contraintes", []), CONTRAINTES, "contraintes")
            m = raisonnement.majorations_pour(d, contraintes)
            return {"majorations": m, "sources": [f"{x['code']} · {x['source_reglementaire']}" for x in m]}
        if nom == "accords_fournisseurs":
            a = raisonnement.accords(d, self.aujourdhui)
            return {"date_du_jour": self.aujourdhui.isoformat(), "accords": a, "sources": [x["source"] for x in a]}
        if nom == "detail_regle":
            r = raisonnement.regle(d, arguments["code"])
            return {**r, "sources": [f"{r['code']} · {r['source_reglementaire']}", r["source_referentiel"]]}
        if nom == "requete_cypher":
            return self.requete_cypher(arguments["cypher"])
        raise KeyError(f"Outil inconnu : {nom}")

    def _tva_sans_contexte(self, ref: str) -> dict:
        """Le taux reste indécidable sans contexte, mais l'éligibilité RGE du produit, elle, ne dépend pas du
        logement : on la joint pour que le LLM ne laisse pas croire qu'un produit inéligible pourrait passer à 5,5 %."""
        demander = ("Demander à Bruno : logement de plus de 2 ans, de moins de 2 ans, ou local professionnel ?")
        eligibilites = raisonnement.fiche_produit(self.driver, ref, self.aujourdhui)["eligibilites"]
        phrases, sources = ["Contexte insuffisant pour trancher le taux."], []
        for e in eligibilites:
            regle = raisonnement.regle(self.driver, e["regle"])
            sources.append(f"{regle['code']} · {regle['source_reglementaire']}")
            if e["eligible"]:
                phrases.append(f"{ref} est éligible à {e['regle']} ({e['justification']}), mais ce taux réduit "
                               "ne vaut que dans le contexte que la règle exige.")
            else:
                phrases.append(f"{ref} n'est pas éligible à {e['regle']} ({e['justification']}) : ce taux réduit "
                               "est exclu quel que soit le logement.")
        phrases.append(demander)
        return {"decision": None, "eligibilites": eligibilites, "message": " ".join(phrases), "sources": sources}


# ---------- Présentation au LLM (LangChain) ----------

def compacter(valeur):
    """Version courte d'un résultat pour le LLM : une liste d'objets aux mêmes clés devient un tableau
    {colonnes, lignes}, sans répéter les noms de champs (l'offre gratuite de Groq limite les jetons par minute)."""
    if isinstance(valeur, dict):
        return {k: compacter(v) for k, v in valeur.items() if v not in (None, [], "")}
    if isinstance(valeur, list):
        if len(valeur) > 1 and all(isinstance(x, dict) for x in valeur):
            colonnes = list(valeur[0])
            if all(list(x) == colonnes for x in valeur):
                return {"colonnes": colonnes, "lignes": [[compacter(x[c]) for c in colonnes] for x in valeur]}
        return [compacter(x) for x in valeur]
    return valeur


_REF = Field(description="Référence produit exacte, ex. KL-BAIE-ALU-02 (voir catalogue)")
Contexte = Literal[tuple(CONTEXTES)]  # type: ignore[valid-type]
Contrainte = Literal[tuple(CONTRAINTES)]  # type: ignore[valid-type]


class _SansArgument(BaseModel):
    pass


class _ArgsRef(BaseModel):
    ref: str = _REF


class _ArgsTva(BaseModel):
    ref: str = _REF
    contextes: list[Contexte] = Field(
        description=" ; ".join(f"{c} = {l}" for c, l in CONTEXTES.items()) + ". Liste vide si inconnu.")


class _ArgsMajorations(BaseModel):
    contraintes: list[Contrainte] = Field(description=" ; ".join(f"{c} = {l}" for c, l in CONTRAINTES.items()))


class _ArgsRegle(BaseModel):
    code: str = Field(description="Code de règle, ex. RGE-FEN-01")


class _ArgsCypher(BaseModel):
    cypher: str = Field(description="Une requête Cypher en lecture seule (MATCH … RETURN …)")


DESCRIPTIONS = {
    "catalogue": (_SansArgument, "Liste des produits (référence, désignation, catégorie, famille, fournisseur). "
                                 "À appeler pour retrouver la référence d'un produit décrit en mots."),
    "fiche_produit": (_ArgsRef, "Tout ce que le référentiel sait d'un produit : prix, temps de pose, performance "
                                "thermique, éligibilité RGE avec justification, accord fournisseur en vigueur ou non."),
    "regle_tva": (_ArgsTva, "Taux de TVA d'un produit selon le contexte du chantier, avec le chemin suivi dans le "
                            "graphe et les sources. Sans contexte connu, ne pas deviner : demander à Bruno."),
    "majorations": (_ArgsMajorations, "Majorations du temps de pose déclenchées par des contraintes de chantier."),
    "accords_fournisseurs": (_SansArgument, "Accords fournisseurs : remise, date de fin, en vigueur aujourd'hui ou non."),
    "detail_regle": (_ArgsRegle, "Détail d'une règle par son code : condition, seuil, taux, mention obligatoire, "
                                 "contextes exigés, source réglementaire."),
}


def _outil(executeur, nom: str, schema: type[BaseModel], description: str) -> BaseTool:
    def appeler(**arguments):
        resultat = executeur.executer(nom, arguments)
        contenu = json.dumps(compacter(resultat), ensure_ascii=False, separators=(",", ":"), default=str)
        return contenu, resultat  # contenu pour le LLM, artifact complet pour le serveur

    return StructuredTool.from_function(func=appeler, name=nom, description=description, args_schema=schema,
                                        response_format="content_and_artifact")


# Chemins clés et exemples : la pratique recommandée pour guider un LLM qui écrit du Cypher (few-shot).
EXEMPLES_CYPHER = """Chemins à utiliser :
- fournisseur d'un produit : (p:Produit)-[:FOURNI_PAR]->(f:Fournisseur {nom: 'K-Line'})
- famille d'un produit : (p:Produit)-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille)
- éligibilité RGE : (p:Produit)-[:ELIGIBLE_A]->(r:Regle) ou -[:NON_ELIGIBLE_A]->
Fournisseurs : K-Line, Deceuninck, Atelier Michel, Bubendorff, Somfy / Bubendorff, Millet Portes & Fenêtres.
Exemples :
- produits K-Line éligibles RGE : MATCH (p:Produit)-[:FOURNI_PAR]->(:Fournisseur {nom: 'K-Line'}), \
(p)-[:ELIGIBLE_A]->(r:Regle) RETURN p.ref, p.designation, r.code
- nombre de produits par famille : MATCH (p:Produit)-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille) \
RETURN f.nom, count(p)
- produit le plus cher à l'achat : MATCH (p:Produit) RETURN p.ref, p.prix_achat_ht ORDER BY p.prix_achat_ht DESC LIMIT 1"""


def outils_langchain(executeur, schema: str | None = None) -> list[BaseTool]:
    """Outils LangChain du copilote. `schema` (texte du schéma Neo4j, lu par LangChain) active l'outil
    `requete_cypher`, réservé aux questions qu'aucun autre outil ne couvre."""
    outils = [_outil(executeur, nom, s, d) for nom, (s, d) in DESCRIPTIONS.items()]
    if schema:
        outils.append(_outil(executeur, "requete_cypher", _ArgsCypher,
                             "En dernier recours, pour une question qu'aucun autre outil ne couvre (compter, lister, "
                             "comparer). Jamais pour une TVA ni une majoration. Requête Cypher en lecture seule sur "
                             f"ce schéma :\n{schema}\n\n{EXEMPLES_CYPHER}"))
    return outils
