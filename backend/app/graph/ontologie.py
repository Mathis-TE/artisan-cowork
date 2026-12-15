"""Le savoir de Bruno qui n'est écrit dans aucune cellule de l'Excel.

L'Excel donne des produits, des règles et des accords, mais pas les liens entre eux :
quelle règle vise quelle catégorie, quelle grandeur thermique on compare au seuil.
Ces liens sont écrits ici, une fois, et versionnés. Le chargeur refuse une catégorie ou
une règle absente de ces tables plutôt que de deviner.
"""

# Catégorie telle qu'écrite dans Grille_Tarifs_Fournisseurs -> famille d'ouvrage.
FAMILLE_PAR_CATEGORIE = {
    "Fenêtres Alu": "Fenêtre",
    "Fenêtres PVC": "Fenêtre",  # contient aussi la porte-fenêtre PVC-PORTE-FEN-05, visée par RGE-FEN-01
    "Fenêtres Bois": "Fenêtre",
    "Baies Vitrées": "Baie vitrée",
    "Portes d'entrée": "Porte d'entrée",
    "Volets Roulants": "Volet",
    "Agencement sur mesure": "Agencement",
}

# La colonne Coef_Uw_Thermique ne mesure pas la même chose selon la famille.
GRANDEUR_PAR_FAMILLE = {
    "Fenêtre": "Uw",  # coefficient de transmission de la fenêtre, W/m²K
    "Baie vitrée": "Uw",
    "Porte d'entrée": "Ud",  # coefficient de la porte, W/m²K
    "Volet": "DeltaR",  # résistance thermique additionnelle, m²K/W
    "Agencement": None,  # mobilier : aucune performance thermique
}

MENUISERIES_EXTERIEURES = ["Fenêtre", "Baie vitrée", "Porte d'entrée", "Volet"]

# Règle (Regles_RGE_2026) -> familles qu'elle vise, d'après sa condition de déclenchement.
FAMILLES_PAR_REGLE = {
    "RGE-FEN-01": ["Fenêtre"],
    "RGE-BAIE-02": ["Baie vitrée"],
    "RGE-PORTE-03": ["Porte d'entrée"],
    "RGE-VOLET-04": ["Volet"],
    # repli quand le produit ne remplit pas le critère RGE, logement de plus de 2 ans
    "TVA-RENO-STD-05": MENUISERIES_EXTERIEURES,
    # agencement mobilier pur ; vaut aussi pour tout ouvrage en logement neuf ou local pro (contexte, étape 2)
    "TVA-NEUF-AGENC-06": ["Agencement"],
    # majorations : déclenchées par une contrainte de chantier, pas par une famille (étape 2)
    "MAJ-CHNT-DEPOSE-07": [],
    "MAJ-CHNT-ACCES-08": [],
    "MAJ-CHNT-CENTRE-09": [],
}

TYPE_PAR_PREFIXE = {"RGE-": "eligibilite_rge", "TVA-": "tva", "MAJ-": "majoration"}
