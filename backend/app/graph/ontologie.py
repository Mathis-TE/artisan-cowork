"""Le savoir de Bruno qui n'est écrit dans aucune cellule de l'Excel.

L'Excel donne des produits, des règles et des accords, mais pas les liens entre eux :
quelle règle vise quelle catégorie, quelle grandeur thermique on compare au seuil.
Ces liens sont écrits ici, une fois, et versionnés. Le chargeur refuse une catégorie ou
une règle absente de ces tables plutôt que de deviner.
"""
from __future__ import annotations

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
    # agencement mobilier pur ; vaut aussi pour tout ouvrage en logement neuf ou local pro (voir IMPOSITIONS)
    "TVA-NEUF-AGENC-06": ["Agencement"],
    # majorations : déclenchées par une contrainte de chantier, pas par une famille (voir DECLENCHEMENTS)
    "MAJ-CHNT-DEPOSE-07": [],
    "MAJ-CHNT-ACCES-08": [],
    "MAJ-CHNT-CENTRE-09": [],
}

# À incrémenter à chaque changement de ce fichier ou du chargeur : le service graph-init de
# docker compose recharge alors un graphe chargé avec une version précédente.
VERSION = 3

TYPE_PAR_PREFIXE = {"RGE-": "eligibilite_rge", "TVA-": "tva", "MAJ-": "majoration"}


# --- Étape 2 : les conditions de chaque règle, rendues explicites ---------------------------
# origine « excel » : écrit dans la colonne Condition_Declenchement ;
# origine « deduit » : absent de l'Excel, déduit de la réglementation citée, à faire valider par Bruno.

# Contexte du logement, déclaré par Bruno pour chaque chantier.
CONTEXTES = {
    "logement_plus_2_ans": "Logement d'habitation achevé depuis plus de 2 ans",
    "logement_moins_2_ans": "Logement de moins de 2 ans (neuf)",
    "local_professionnel": "Local professionnel",
}

# Contrainte de chantier, relevée sur place.
CONTRAINTES = {
    "depose_totale": "Dépose intégrale de l'ancien dormant scellé dans la maçonnerie",
    "etage_sans_ascenseur": "À partir du 2e étage sans ascenseur, ou accès difficile",
    "hyper_centre_abf": "Hyper-centre piéton ou zone protégée ABF",
}

# (Regle)-[:EXIGE]->(Contexte) : la règle ne vaut que dans ce contexte.
EXIGENCES = [
    ("RGE-FEN-01", "logement_plus_2_ans", "excel"),
    ("RGE-BAIE-02", "logement_plus_2_ans", "excel"),
    ("RGE-PORTE-03", "logement_plus_2_ans", "excel"),
    # la condition Excel ne parle que du Delta R, mais le taux réduit à 5,5 % (CGI art. 278-0 bis A)
    # n'existe que pour un logement de plus de 2 ans ; c'est aussi ce que fait le moteur de calcul
    ("RGE-VOLET-04", "logement_plus_2_ans", "deduit"),
    ("TVA-RENO-STD-05", "logement_plus_2_ans", "excel"),
]

# (Contexte)-[:IMPOSE]->(Regle) : le contexte suffit à fixer la règle, quel que soit le produit.
IMPOSITIONS = [
    ("logement_moins_2_ans", "TVA-NEUF-AGENC-06", "excel"),
    ("local_professionnel", "TVA-NEUF-AGENC-06", "excel"),
]

# (Contrainte)-[:DECLENCHE]->(Regle) : la contrainte ajoute une majoration du temps de pose.
DECLENCHEMENTS = [
    ("depose_totale", "MAJ-CHNT-DEPOSE-07", "excel"),
    ("etage_sans_ascenseur", "MAJ-CHNT-ACCES-08", "excel"),
    ("hyper_centre_abf", "MAJ-CHNT-CENTRE-09", "excel"),
]

# (Regle RGE)-[:SINON]->(Regle) : taux appliqué quand le produit ne remplit pas le critère RGE
# (« logement > 2 ans ne répondant pas aux critères RGE », condition de TVA-RENO-STD-05).
REPLI_RGE = "TVA-RENO-STD-05"

# Quand plusieurs règles de TVA s'appliquent, la plus petite priorité l'emporte :
# le contexte (neuf, local pro) et l'agencement fixent 20 % avant tout examen RGE,
# puis le 5,5 % si le produit est éligible, sinon le 10 %.
PRIORITE_TVA = {
    "TVA-NEUF-AGENC-06": 1,
    "RGE-FEN-01": 2,
    "RGE-BAIE-02": 2,
    "RGE-PORTE-03": 2,
    "RGE-VOLET-04": 2,
    "TVA-RENO-STD-05": 3,
}

# Conditions écrites dans l'Excel mais impossibles à vérifier avec les données du référentiel.
CONDITIONS_NON_VERIFIABLES = {
    "RGE-FEN-01": ["Sw >= 0.3 : le facteur solaire des produits ne figure pas dans le référentiel"],
}

# --- Étape 3 : alias de références (factures / notes de chantier) et fournisseurs externes ---

# Alias (code brut sur facture ou note terrain) -> référence canonique dans Grille_Tarifs_Fournisseurs.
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

# Fournisseurs externes présents sur les factures scannées / exports comptables (hors grille tarifaire principale).
FOURNISSEURS_EXTERNES: dict[str, list[str]] = {
    "KPRO Menuiseries": ["KPRO", "KPRO MENUISERIES", "K-PRO"],
    "Menuiz'Ouest": ["MENUIZ'OUEST", "MENUIZ OUEST", "MENUIZOUEST"],
    "FenêtrAlu SAS": ["FENETRALU", "FENETRALU SAS", "FENÊTRALU", "FENÊTRALU SAS"],
}


def resoudre_alias_produit(code_brut: str | None) -> str | None:
    """Résout une référence fournisseur brute (ex. 'FENPVC2V', 'BAIE ALU 240') vers la réf canonique."""
    if not code_brut:
        return None
    cle = " ".join(code_brut.strip().upper().split())
    if cle in ALIAS_PRODUITS:
        return ALIAS_PRODUITS[cle]
    compact = cle.replace("-", "").replace(" ", "")
    for alias, ref in ALIAS_PRODUITS.items():
        if alias.replace("-", "").replace(" ", "") == compact:
            return ref
    return None
