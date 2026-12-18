"""Charge le référentiel de Bruno dans Neo4j.

    python -m app.graph.charger                   # vide le référentiel du graphe puis le recharge depuis l'Excel
    python -m app.graph.charger --si-necessaire   # ne fait rien si le graphe est déjà chargé avec cette version
                                                  # de l'ontologie (ontologie.VERSION)

Le rechargement ne touche qu'aux nœuds du référentiel (LABELS ci-dessous).
"""
import argparse
import sys

from neo4j import Driver

from .connexion import creer_driver
from .deriver import deriver_eligibilites
from .extraction import Referentiel, lire_referentiel
from .ontologie import VERSION

# label -> propriété identifiante
LABELS = {
    "Produit": "ref",
    "Alias": "code",
    "Categorie": "nom",
    "Famille": "nom",
    "Fournisseur": "nom",
    "Accord": "id",
    "Regle": "code",
    "Contexte": "code",
    "Contrainte": "code",
    "Referentiel": "nom",  # un seul nœud : la version de l'ontologie chargée
}

# (attribut du Referentiel, requête). Pour un nœud, chaque ligne envoyée est
# {"props": propriétés du nœud, + les clés qui servent aux relations} ; une relation est envoyée telle quelle.
NOEUDS = [
    ("familles", """
        UNWIND $lignes AS l
        MERGE (f:Famille {nom: l.props.nom}) SET f += l.props"""),
    ("categories", """
        UNWIND $lignes AS l
        MERGE (c:Categorie {nom: l.props.nom}) SET c += l.props
        WITH c, l MATCH (f:Famille {nom: l.famille})
        MERGE (c)-[:FAIT_PARTIE_DE]->(f)"""),
    ("fournisseurs", """
        UNWIND $lignes AS l
        MERGE (f:Fournisseur {nom: l.props.nom}) SET f += l.props"""),
    ("fournisseurs_externes", """
        UNWIND $lignes AS l
        MERGE (f:Fournisseur {nom: l.props.nom}) SET f += l.props"""),
    ("produits", """
        UNWIND $lignes AS l
        MERGE (p:Produit {ref: l.props.ref}) SET p += l.props
        WITH p, l MATCH (c:Categorie {nom: l.categorie}), (f:Fournisseur {nom: l.fournisseur})
        MERGE (p)-[:APPARTIENT_A]->(c)
        MERGE (p)-[:FOURNI_PAR]->(f)"""),
    ("alias", """
        UNWIND $lignes AS l
        MERGE (a:Alias {code: l.props.code}) SET a += l.props
        WITH a, l MATCH (p:Produit {ref: l.produit_ref})
        MERGE (a)-[:CORRESPOND_A]->(p)"""),
    ("accords", """
        UNWIND $lignes AS l
        MERGE (a:Accord {id: l.props.id}) SET a += l.props
        WITH a, l MATCH (f:Fournisseur {nom: l.fournisseur})
        MERGE (f)-[:A_NEGOCIE]->(a)"""),
    ("regles", """
        UNWIND $lignes AS l
        MERGE (r:Regle {code: l.props.code}) SET r += l.props"""),
    ("contextes", """
        UNWIND $lignes AS l
        MERGE (c:Contexte {code: l.props.code}) SET c += l.props"""),
    ("contraintes", """
        UNWIND $lignes AS l
        MERGE (c:Contrainte {code: l.props.code}) SET c += l.props"""),
]

RELATIONS = [
    ("applications", """
        UNWIND $lignes AS l
        MATCH (r:Regle {code: l.code}), (f:Famille {nom: l.famille})
        MERGE (r)-[:S_APPLIQUE_A]->(f)"""),
    ("exigences", """
        UNWIND $lignes AS l
        MATCH (r:Regle {code: l.regle}), (c:Contexte {code: l.contexte})
        MERGE (r)-[e:EXIGE]->(c) SET e.origine = l.origine"""),
    ("impositions", """
        UNWIND $lignes AS l
        MATCH (c:Contexte {code: l.contexte}), (r:Regle {code: l.regle})
        MERGE (c)-[i:IMPOSE]->(r) SET i.origine = l.origine"""),
    ("declenchements", """
        UNWIND $lignes AS l
        MATCH (c:Contrainte {code: l.contrainte}), (r:Regle {code: l.regle})
        MERGE (c)-[d:DECLENCHE]->(r) SET d.origine = l.origine"""),
    ("replis", """
        UNWIND $lignes AS l
        MATCH (r:Regle {code: l.regle}), (s:Regle {code: l.repli})
        MERGE (r)-[x:SINON]->(s) SET x.origine = l.origine"""),
]

# clés de relation, retirées des propriétés du nœud
CLES_DE_RELATION = {"categorie", "fournisseur", "famille", "produit_ref"}


def _lignes_noeud(source: list[dict]) -> list[dict]:
    return [
        {"props": {k: v for k, v in d.items() if k not in CLES_DE_RELATION},
         **{k: v for k, v in d.items() if k in CLES_DE_RELATION}}
        for d in source
    ]


def creer_contraintes(driver: Driver) -> None:
    """Contraintes d'unicité Neo4j sur la clé de chaque label : un MERGE ne peut pas créer de doublon."""
    for label, cle in LABELS.items():
        driver.execute_query(
            f"CREATE CONSTRAINT {label.lower()}_{cle} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{cle} IS UNIQUE"
        )


def vider(driver: Driver) -> None:
    """Supprime les nœuds du référentiel (et leurs relations), sans toucher au reste du graphe."""
    driver.execute_query("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) DETACH DELETE n", labels=list(LABELS))


def version_chargee(driver: Driver) -> int | None:
    """Version de l'ontologie actuellement chargée dans le graphe, ou None si le graphe est vide."""
    # labels(n) plutôt que (n:Referentiel) : pas d'avertissement « label inconnu » sur une base neuve
    records, _, _ = driver.execute_query(
        "MATCH (n) WHERE 'Referentiel' IN labels(n) RETURN properties(n)['version'] AS v")
    return records[0]["v"] if records else None


def charger(driver: Driver, ref: Referentiel) -> None:
    """Écrit le référentiel dans le graphe : les nœuds, puis les relations, puis les éligibilités RGE calculées, et
    enfin la version chargée.
    """
    creer_contraintes(driver)
    for attribut, requete in NOEUDS:
        driver.execute_query(requete, lignes=_lignes_noeud(getattr(ref, attribut)))
    for attribut, requete in RELATIONS:
        driver.execute_query(requete, lignes=getattr(ref, attribut))
    deriver_eligibilites(driver)
    driver.execute_query("MERGE (r:Referentiel {nom: 'Ateliers Michel'}) SET r.version = $v, r.charge_le = datetime()",
                         v=VERSION)


def compter(driver: Driver) -> dict[str, int]:
    """Nombre de nœuds par label et de relations par type, affiché après un chargement pour vérifier."""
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
    """Commande en ligne : recharge le graphe, ou ne fait rien si la bonne version est déjà là (`--si-necessaire`,
    utilisé par le service graph-init de docker compose).
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--si-necessaire", action="store_true",
                        help="ne recharge pas si le graphe est déjà chargé avec cette version de l'ontologie")
    args = parser.parse_args(argv)

    with creer_driver() as driver:
        driver.verify_connectivity()
        deja = version_chargee(driver)
        if args.si_necessaire and deja == VERSION:
            print(f"Graphe déjà chargé (ontologie v{VERSION}) : rien à faire. Relancer sans --si-necessaire pour recharger.")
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
