"""Connexion à Neo4j, configurée uniquement par variables d'environnement (aucun secret dans le dépôt).

- NEO4J_URI       bolt://localhost:7687 en local, neo4j+s://xxxx.databases.neo4j.io sur AuraDB
- NEO4J_USER      neo4j par défaut
- NEO4J_PASSWORD  absent en local (Neo4j lancé sans authentification par docker compose)
"""
import os

from neo4j import Driver, GraphDatabase


def creer_driver() -> Driver:
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    mot_de_passe = os.getenv("NEO4J_PASSWORD")
    auth = (os.getenv("NEO4J_USER", "neo4j"), mot_de_passe) if mot_de_passe else None
    return GraphDatabase.driver(uri, auth=auth)
