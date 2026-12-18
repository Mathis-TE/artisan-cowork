"""Accords fournisseurs : la base fait foi (renégociation saisie dans l'application), le graphe en est le reflet."""
from neo4j import Driver
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import Accord

REQUETE = """
UNWIND $lignes AS l
MATCH (f:Fournisseur {nom: l.fournisseur})
OPTIONAL MATCH (f)-[:A_NEGOCIE]->(ancien:Accord)
WITH f, l, count(ancien) AS n
FOREACH (_ IN CASE WHEN n = 0 THEN [1] ELSE [] END |
  CREATE (f)-[:A_NEGOCIE]->(:Accord {id: 'ACC-' + l.fournisseur, source_referentiel: "Saisi dans l'application"}))
WITH f, l
MATCH (f)-[:A_NEGOCIE]->(a:Accord)
SET a.actif = l.actif, a.remise_pct = l.remise_pct, a.date_fin = l.date_fin, a.note = l.note
"""


def synchroniser_accords(driver: Driver, db: Session) -> int:
    """Recopie dans le graphe l'état de chaque accord de la base (actif, remise, date de fin). Un fournisseur sans
    nœud Accord en reçoit un. Renvoie le nombre d'accords.
    """
    accords = list(db.scalars(select(Accord).options(joinedload(Accord.fournisseur))).unique())
    lignes = [{"fournisseur": a.fournisseur.nom, "actif": a.accord_actif, "remise_pct": float(a.remise_pct or 0),
               "date_fin": a.date_fin, "note": a.note} for a in accords]
    driver.execute_query(REQUETE, lignes=lignes)
    return len(accords)
