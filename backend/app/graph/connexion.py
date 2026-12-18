"""Connexion à Neo4j, configurée uniquement par variables d'environnement (aucun secret dans le dépôt).

- NEO4J_URI       bolt://localhost:7687 en local, neo4j+s://xxxx.databases.neo4j.io sur AuraDB
- NEO4J_USER      neo4j par défaut
- NEO4J_PASSWORD  absent en local (Neo4j lancé sans authentification par docker compose)
"""
import os

from neo4j import Driver, GraphDatabase


def creer_driver() -> Driver:
    """Driver Neo4j configuré par l'environnement. Il ne se connecte qu'à la première requête : l'API démarre même
    si le graphe est absent.
    """
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    mot_de_passe = os.getenv("NEO4J_PASSWORD")
    auth = (os.getenv("NEO4J_USER", "neo4j"), mot_de_passe) if mot_de_passe else None
    # Neo4j absent (ex. CI sans graphe) : on échoue vite pour que l'API bascule sur le moteur SQL,
    # au lieu de réessayer 30 s (valeur par défaut du driver) à chaque requête.
    return GraphDatabase.driver(
        uri, auth=auth, connection_timeout=2, max_transaction_retry_time=0, connection_acquisition_timeout=3,
    )
