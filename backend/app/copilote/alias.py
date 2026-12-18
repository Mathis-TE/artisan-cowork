"""Appellations de terrain de Bruno (notes, factures) vers les références du catalogue.

Recopié de la branche feature/integration-llm-huggingface (Daryl). Les clés sont comparées après
normalisation : majuscules, sans accents, tirets et espaces multiples ramenés à un espace.
"""

ALIAS_PRODUITS: dict[str, str] = {
    "FENPVC2V": "PVC-FEN-CONF-04",
    "FEN PVC 2V": "PVC-FEN-CONF-04",
    "FEN-PVC-2V": "PVC-FEN-CONF-04",
    "PF PVC": "PVC-PORTE-FEN-05",
    "PF-PVC": "PVC-PORTE-FEN-05",
    "PFPVC": "PVC-PORTE-FEN-05",
    "FEN-ALU-1V": "KL-FEN-ALU-01",
    "FEN ALU 1V": "KL-FEN-ALU-01",
    "FEN-ALU-2V": "KL-FEN-ALU-01",
    "FEN ALU 2V": "KL-FEN-ALU-01",
    "BAIE ALU 240": "KL-BAIE-ALU-02",
    "BAIE-ALU-240": "KL-BAIE-ALU-02",
    "BAIEALU240": "KL-BAIE-ALU-02",
    "BAIE GALANDAGE": "KL-BAIE-GALAND-14",
    "PE ALU": "KL-PORTE-ALU-03",
    "PE-ALU": "KL-PORTE-ALU-03",
    "PORTE ALU": "KL-PORTE-ALU-03",
    "FEN-BOIS-2V": "BOIS-FEN-CHENE-06",
    "FEN BOIS 2V": "BOIS-FEN-CHENE-06",
    "FENBOIS2V": "BOIS-FEN-CHENE-06",
    "PE BOIS": "BOIS-PORTE-MASSIF-07",
    "PE-BOIS": "BOIS-PORTE-MASSIF-07",
    "VR-ELEC": "VR-ELEC-SOMFY-09",
    "VR ELEC": "VR-ELEC-SOMFY-09",
    "VR ELEC SOMFY": "VR-ELEC-SOMFY-09",
    "VR-ELEC-SOMFY": "VR-ELEC-SOMFY-09",
    "VR-SOLAIRE": "VR-SOLAIRE-BUB-08",
    "VR SOLAIRE": "VR-SOLAIRE-BUB-08",
    "FEN-PVC-1V": "PVC-OSCILLO-015",
    "FEN PVC 1V": "PVC-OSCILLO-015",
}


def normaliser(texte: str) -> str:
    """Forme comparable d'une appellation : majuscules, sans accents, tirets et espaces ramenés à un espace (« fen-
    pvc 2v » -> « FEN PVC 2V »).
    """
    import re
    import unicodedata

    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[\s\-_]+", " ", sans_accents.upper()).strip()


ALIAS_NORMALISES: dict[str, str] = {normaliser(k): v for k, v in ALIAS_PRODUITS.items()}
