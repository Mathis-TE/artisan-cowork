"""Lit le référentiel Excel et le met à la forme du graphe : des nœuds et des relations, sans Neo4j."""
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from ..imports.referentiel import chemin_referentiel, nom_fournisseur, nombre_fr
from .ontologie import (
    ALIAS_PRODUITS,
    CONDITIONS_NON_VERIFIABLES,
    CONTEXTES,
    CONTRAINTES,
    DECLENCHEMENTS,
    EXIGENCES,
    FAMILLE_PAR_CATEGORIE,
    FAMILLES_PAR_REGLE,
    FOURNISSEURS_EXTERNES,
    GRANDEUR_PAR_FAMILLE,
    IMPOSITIONS,
    PRIORITE_TVA,
    REPLI_RGE,
    TYPE_PAR_PREFIXE,
)

FICHIER_SOURCE = "2-Referentiels-Ateliers-Michel.xlsx"


@dataclass
class Referentiel:
    """Le référentiel mis à la forme du graphe : une liste de nœuds ou de relations par attribut. Chaque nœud garde
    `source_referentiel` (fichier › onglet › ligne), que le copilote cite.
    """
    produits: list[dict] = field(default_factory=list)
    categories: list[dict] = field(default_factory=list)
    familles: list[dict] = field(default_factory=list)
    fournisseurs: list[dict] = field(default_factory=list)
    accords: list[dict] = field(default_factory=list)
    regles: list[dict] = field(default_factory=list)
    applications: list[dict] = field(default_factory=list)  # (Regle)-[:S_APPLIQUE_A]->(Famille)
    # étape 2 : conditions des règles
    contextes: list[dict] = field(default_factory=list)
    contraintes: list[dict] = field(default_factory=list)
    exigences: list[dict] = field(default_factory=list)  # (Regle)-[:EXIGE]->(Contexte)
    impositions: list[dict] = field(default_factory=list)  # (Contexte)-[:IMPOSE]->(Regle)
    declenchements: list[dict] = field(default_factory=list)  # (Contrainte)-[:DECLENCHE]->(Regle)
    replis: list[dict] = field(default_factory=list)  # (Regle RGE)-[:SINON]->(Regle)
    # étape 3 : alias de références et fournisseurs externes de facturation
    alias: list[dict] = field(default_factory=list)  # (Alias)-[:CORRESPOND_A]->(Produit)
    fournisseurs_externes: list[dict] = field(default_factory=list)


def _source(feuille: str, ligne: int) -> str:
    return f"{FICHIER_SOURCE} › {feuille} › ligne {ligne}"


def parser_seuil(texte: str | None) -> tuple[str, str, float] | None:
    """'<= 1.30 W/m²K' -> ('Uw', '<=', 1.3) ; 'Delta R > 0.22 m²K/W' -> ('DeltaR', '>', 0.22)."""
    if not texte:
        return None
    m = re.search(r"(<=|>=|<|>)\s*([0-9]+[.,]?[0-9]*)", texte)
    if not m:
        return None
    if texte.strip().startswith("Ud"):
        grandeur = "Ud"
    elif "delta r" in texte.lower():
        grandeur = "DeltaR"
    else:
        grandeur = "Uw"  # seuil sans préfixe : la colonne s'appelle Seuil_Technique_Uw
    return grandeur, m.group(1), float(m.group(2).replace(",", "."))


def _type_regle(code: str) -> str:
    for prefixe, type_ in TYPE_PAR_PREFIXE.items():
        if code.startswith(prefixe):
            return type_
    raise ValueError(f"Règle {code} : préfixe inconnu, à ajouter dans ontologie.TYPE_PAR_PREFIXE")


def _lignes(wb, feuille: str):
    """(numéro de ligne Excel, valeurs) pour chaque ligne non vide après l'en-tête."""
    for n, r in enumerate(wb[feuille].iter_rows(min_row=2, values_only=True), start=2):
        if r[0]:
            yield n, r


def lire_referentiel(chemin: Path | None = None) -> Referentiel:
    """Lit les trois onglets du fichier Excel (tarifs, règles, accords) et y ajoute les conditions écrites dans
    ontologie.py.

    Une catégorie ou une règle inconnue de l'ontologie arrête le chargement avec un message qui dit quoi
    compléter : mieux vaut un échec clair qu'un graphe incomplet.
    """
    wb = load_workbook(chemin or chemin_referentiel(), read_only=True, data_only=True)
    ref = Referentiel()
    fournisseurs: dict[str, dict] = {}

    def fournisseur(brut: str, feuille: str, ligne: int) -> str:
        nom, interne = nom_fournisseur(brut)
        fournisseurs.setdefault(nom, {"nom": nom, "interne": interne, "source_referentiel": _source(feuille, ligne)})
        return nom

    feuille = "Grille_Tarifs_Fournisseurs"
    for n, r in _lignes(wb, feuille):
        categorie = r[1]
        if categorie not in FAMILLE_PAR_CATEGORIE:
            raise ValueError(f"{feuille} ligne {n} : catégorie « {categorie} » absente de ontologie.FAMILLE_PAR_CATEGORIE")
        grandeur = GRANDEUR_PAR_FAMILLE[FAMILLE_PAR_CATEGORIE[categorie]]
        ref.produits.append({
            "ref": r[0],
            "categorie": categorie,
            "fournisseur": fournisseur(r[2], feuille, n),
            "designation": r[3],
            "dimensions": str(r[4]).replace(" x ", " × ") if r[4] else None,
            "prix_achat_ht": nombre_fr(r[5]),
            "coef_marge": nombre_fr(r[6]),
            "prix_vente_base_ht": nombre_fr(r[7]),
            "temps_pose_h": nombre_fr(r[8]),
            "taux_horaire_pose_ht": nombre_fr(r[9]),
            "coef_thermique": nombre_fr(r[10]) if grandeur else None,
            "grandeur_thermique": grandeur,
            "source_catalogue": r[11] or None,
            "source_referentiel": _source(feuille, n),
        })

    categories = sorted({p["categorie"] for p in ref.produits})
    ref.categories = [{"nom": c, "famille": FAMILLE_PAR_CATEGORIE[c]} for c in categories]
    ref.familles = [{"nom": f, "grandeur_thermique": g} for f, g in GRANDEUR_PAR_FAMILLE.items()]

    feuille = "Regles_RGE_2026"
    for n, r in _lignes(wb, feuille):
        code = r[0]
        if code not in FAMILLES_PAR_REGLE:
            raise ValueError(f"{feuille} ligne {n} : règle {code} absente de ontologie.FAMILLES_PAR_REGLE")
        type_ = _type_regle(code)
        seuil = parser_seuil(r[3])
        ref.regles.append({
            "code": code,
            "libelle": r[1],
            "type": type_,
            "condition": r[2],
            "seuil_texte": r[3],
            "seuil_grandeur": seuil[0] if seuil else None,
            "seuil_operateur": seuil[1] if seuil else None,
            "seuil_valeur": seuil[2] if seuil else None,
            # une majoration ne fixe pas la TVA : on garde la cellule brute mais pas de taux
            "taux_tva": None if type_ == "majoration" else nombre_fr(r[4]),
            "taux_tva_source": r[4],
            "majoration_pose_pct": nombre_fr(r[5]) or 0.0,
            "mention_obligatoire": r[6],
            "source_reglementaire": r[7],
            "source_referentiel": _source(feuille, n),
            "priorite": PRIORITE_TVA.get(code),
            "conditions_non_verifiables": CONDITIONS_NON_VERIFIABLES.get(code, []),
        })
        ref.applications += [{"code": code, "famille": f} for f in FAMILLES_PAR_REGLE[code]]

    feuille = "Accords_Fournisseurs"
    for n, r in _lignes(wb, feuille):
        nom = fournisseur(r[0], feuille, n)
        fin = r[3] if isinstance(r[3], date) else (date.fromisoformat(str(r[3])[:10]) if r[3] else None)
        ref.accords.append({
            "id": f"ACC-{nom}-{fin}",
            "fournisseur": nom,
            "actif": str(r[1]).strip().lower() == "oui",
            "remise_pct": nombre_fr(r[2]) or 0.0,
            "date_fin": fin,
            "note": r[4],
            "source_referentiel": _source(feuille, n),
        })

    ref.fournisseurs = list(fournisseurs.values())
    _expliciter(ref)
    return ref


def _expliciter(ref: Referentiel) -> None:
    """Ajoute les conditions des règles écrites dans ontologie.py, en vérifiant qu'elles visent des règles réelles."""
    codes = {r["code"] for r in ref.regles}
    ref.contextes = [{"code": c, "libelle": l} for c, l in CONTEXTES.items()]
    ref.contraintes = [{"code": c, "libelle": l} for c, l in CONTRAINTES.items()]
    ref.exigences = [{"regle": r, "contexte": c, "origine": o} for r, c, o in EXIGENCES]
    ref.impositions = [{"contexte": c, "regle": r, "origine": o} for c, r, o in IMPOSITIONS]
    ref.declenchements = [{"contrainte": c, "regle": r, "origine": o} for c, r, o in DECLENCHEMENTS]
    ref.replis = [{"regle": r["code"], "repli": REPLI_RGE, "origine": "excel"}
                  for r in ref.regles if r["type"] == "eligibilite_rge"]
    references = ([e["regle"] for e in ref.exigences] + [i["regle"] for i in ref.impositions]
                  + [d["regle"] for d in ref.declenchements] + [REPLI_RGE] + list(PRIORITE_TVA)
                  + list(CONDITIONS_NON_VERIFIABLES))
    inconnues = sorted(set(references) - codes)
    if inconnues:
        raise ValueError(f"ontologie.py cite des règles absentes de l'Excel : {', '.join(inconnues)}")

    refs_produits = {p["ref"] for p in ref.produits}
    refs_alias_inconnues = sorted(set(ALIAS_PRODUITS.values()) - refs_produits)
    if refs_alias_inconnues:
        raise ValueError(f"ontologie.ALIAS_PRODUITS cite des produits absents de l'Excel : {', '.join(refs_alias_inconnues)}")
    ref.alias = [
        {"code": code, "produit_ref": prod_ref, "source_referentiel": "ontologie.ALIAS_PRODUITS"}
        for code, prod_ref in sorted(ALIAS_PRODUITS.items())
    ]
    ref.fournisseurs_externes = [
        {
            "nom": nom,
            "interne": False,
            "externe_facturation": True,
            "alias_factures": aliases,
            "source_referentiel": "ontologie.FOURNISSEURS_EXTERNES",
        }
        for nom, aliases in FOURNISSEURS_EXTERNES.items()
    ]
