"""Moteur de calcul déterministe : prix, pose, TVA et alertes d'accords.

Des fonctions pures, sans base ni réseau : à données égales, toujours le même résultat. Aucun montant n'est
jamais calculé par un LLM. `domaines/devis/chiffrage.py` (MoteurChiffrage) les utilise avec les données de la
base.
"""
