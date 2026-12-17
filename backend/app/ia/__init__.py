"""Fournisseurs d'IA externes (OCR, transcription), derrière des interfaces communes.

Un fournisseur se remplace sans toucher aux domaines : il suffit d'une nouvelle sous-classe et de la
déclarer dans la fabrique `depuis_env` correspondante (les clés sont lues dans les variables d'environnement).
"""
