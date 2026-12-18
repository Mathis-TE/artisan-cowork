"""Catalogue : la base SQL fait foi, le graphe en est le reflet.

Après chaque ajout, modification ou suppression d'un produit dans l'application, et au démarrage de l'API,
les nœuds Produit du graphe sont réalignés sur la base : propriétés, catégorie, fournisseur, puis éligibilités
RGE recalculées. Un rechargement du graphe depuis l'Excel est donc rattrapé au démarrage suivant.
"""

from neo4j import Driver
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import Produit
from .deriver import deriver_eligibilites
from .ontologie import FAMILLE_PAR_CATEGORIE, GRANDEUR_PAR_FAMILLE


SOURCE_APPLICATION = "Saisi dans l'application"

REQUETE_MAJ = """
UNWIND $lignes AS l
MERGE (p:Produit {ref: l.props.ref})
ON CREATE SET p.source_referentiel = $source
SET p += l.props
WITH p, l
OPTIONAL MATCH (p)-[a:APPARTIENT_A|FOURNI_PAR]->()
DELETE a
WITH DISTINCT p, l
MATCH (c:Categorie {nom: l.categorie}), (f:Fournisseur {nom: l.fournisseur})
MERGE (p)-[:APPARTIENT_A]->(c)
MERGE (p)-[:FOURNI_PAR]->(f)
"""

REQUETE_RETRAIT = "MATCH (p:Produit) WHERE NOT p.ref IN $refs DETACH DELETE p"


def _nombre(v) -> float | None:
    return float(v) if v is not None else None


def ligne_graphe(p: Produit) -> dict:
    """Propriétés d'un nœud Produit à partir de la ligne de la base. La grandeur thermique (Uw, Ud ou Delta R)
    dépend de la famille du produit : c'est elle que comparent les règles RGE.
    """
    grandeur = GRANDEUR_PAR_FAMILLE.get(FAMILLE_PAR_CATEGORIE.get(p.categorie, ""))
    return {
        "categorie": p.categorie,
        "fournisseur": p.fournisseur.nom,
        "props": {
            "ref": p.ref,
            "designation": p.designation,
            "dimensions": p.dimensions or None,
            "prix_achat_ht": _nombre(p.prix_achat_ht),
            "coef_marge": _nombre(p.coef_marge),
            "prix_vente_base_ht": round(float(p.prix_achat_ht) * float(p.coef_marge), 2),
            "temps_pose_h": _nombre(p.temps_pose_h),
            "taux_horaire_pose_ht": _nombre(p.taux_horaire_pose),
            "coef_thermique": _nombre(p.uw) if grandeur else None,
            "grandeur_thermique": grandeur,
            "source_catalogue": p.source or None,
        },
    }


def synchroniser_produits(driver: Driver, db: Session) -> int:
    """Aligne les nœuds Produit du graphe sur la base. Renvoie le nombre de produits synchronisés."""
    produits = list(db.scalars(select(Produit).options(joinedload(Produit.fournisseur))).unique())
    lignes = [ligne_graphe(p) for p in produits]
    driver.execute_query(REQUETE_MAJ, lignes=lignes, source=SOURCE_APPLICATION)
    driver.execute_query(REQUETE_RETRAIT, refs=[p.ref for p in produits])
    deriver_eligibilites(driver)
    return len(produits)
