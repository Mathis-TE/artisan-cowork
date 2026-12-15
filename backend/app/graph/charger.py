"""Charge le référentiel de Bruno dans Neo4j.

    python -m app.graph.charger            # vide le référentiel du graphe puis le recharge depuis l'Excel
    python -m app.graph.charger --si-vide  # ne fait rien si le graphe contient déjà des produits

Le rechargement ne touche qu'aux nœuds du référentiel (LABELS ci-dessous).
"""
import argparse
import sys

from neo4j import Driver

from .connexion import creer_driver
from .extraction import Referentiel, lire_referentiel

# label -> propriété identifiante
LABELS = {
    "Produit": "ref",
    "Categorie": "nom",
    "Famille": "nom",
    "Fournisseur": "nom",
    "Accord": "id",
    "Regle": "code",
}

# Chaque ligne envoyée à Neo4j : {"props": propriétés du nœud, + les clés qui servent aux relations}.
REQUETES = [
    ("Famille", """
        UNWIND $lignes AS l
        MERGE (f:Famille {nom: l.props.nom}) SET f += l.props"""),
    ("Categorie", """
        UNWIND $lignes AS l
        MERGE (c:Categorie {nom: l.props.nom}) SET c += l.props
        WITH c, l MATCH (f:Famille {nom: l.famille})
        MERGE (c)-[:FAIT_PARTIE_DE]->(f)"""),
    ("Fournisseur", """
        UNWIND $lignes AS l
        MERGE (f:Fournisseur {nom: l.props.nom}) SET f += l.props"""),
    ("Produit", """
        UNWIND $lignes AS l
        MERGE (p:Produit {ref: l.props.ref}) SET p += l.props
        WITH p, l MATCH (c:Categorie {nom: l.categorie}), (f:Fournisseur {nom: l.fournisseur})
        MERGE (p)-[:APPARTIENT_A]->(c)
        MERGE (p)-[:FOURNI_PAR]->(f)"""),
    ("Accord", """
        UNWIND $lignes AS l
        MERGE (a:Accord {id: l.props.id}) SET a += l.props
        WITH a, l MATCH (f:Fournisseur {nom: l.fournisseur})
        MERGE (f)-[:A_NEGOCIE]->(a)"""),
    ("Regle", """
        UNWIND $lignes AS l
        MERGE (r:Regle {code: l.props.code}) SET r += l.props"""),
    ("S_APPLIQUE_A", """
        UNWIND $lignes AS l
        MATCH (r:Regle {code: l.code}), (f:Famille {nom: l.famille})
        MERGE (r)-[:S_APPLIQUE_A]->(f)"""),
]

# clés de relation, retirées des propriétés du nœud
CLES_DE_RELATION = {"categorie", "fournisseur", "famille"}


def _lignes(ref: Referentiel, cible: str) -> list[dict]:
    if cible == "S_APPLIQUE_A":
        return ref.applications
    source = {
        "Famille": ref.familles,
        "Categorie": ref.categories,
        "Fournisseur": ref.fournisseurs,
        "Produit": ref.produits,
        "Accord": ref.accords,
        "Regle": ref.regles,
    }[cible]
    return [
        {"props": {k: v for k, v in d.items() if k not in CLES_DE_RELATION},
         **{k: v for k, v in d.items() if k in CLES_DE_RELATION}}
        for d in source
    ]


def creer_contraintes(driver: Driver) -> None:
    for label, cle in LABELS.items():
        driver.execute_query(
            f"CREATE CONSTRAINT {label.lower()}_{cle} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{cle} IS UNIQUE"
        )


def vider(driver: Driver) -> None:
    driver.execute_query("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) DETACH DELETE n", labels=list(LABELS))


def est_vide(driver: Driver) -> bool:
    # labels(n) plutôt que (p:Produit) : pas d'avertissement « label inconnu » sur une base neuve
    records, _, _ = driver.execute_query("MATCH (n) WHERE 'Produit' IN labels(n) RETURN count(n) AS n")
    return records[0]["n"] == 0


def charger(driver: Driver, ref: Referentiel) -> None:
    creer_contraintes(driver)
    for cible, requete in REQUETES:
        driver.execute_query(requete, lignes=_lignes(ref, cible))


def compter(driver: Driver) -> dict[str, int]:
    records, _, _ = driver.execute_query(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) "
        "RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label",
        labels=list(LABELS),
    )
    nb = {r["label"]: r["n"] for r in records}
    records, _, _ = driver.execute_query("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY type")
    nb.update({r["type"]: r["n"] for r in records})
    return nb


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--si-vide", action="store_true", help="ne recharge pas si le graphe contient déjà des produits")
    args = parser.parse_args(argv)

    with creer_driver() as driver:
        driver.verify_connectivity()
        if args.si_vide and not est_vide(driver):
            print("Graphe déjà chargé : rien à faire (relancer sans --si-vide pour recharger depuis l'Excel).")
            return 0
        ref = lire_referentiel()
        vider(driver)
        charger(driver, ref)
        for nom, n in compter(driver).items():
            print(f"  {nom:<16} {n}")
    print("Référentiel chargé dans Neo4j.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
