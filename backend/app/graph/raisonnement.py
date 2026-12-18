"""Questions posées au graphe : quelle TVA pour ce produit dans ce contexte, quelles majorations pour ces contraintes.

La décision suit uniquement les relations du graphe :
  1. les règles candidates sont celles qu'un contexte IMPOSE, celles de TVA qui S_APPLIQUE_A la famille
     du produit, et les règles RGE auxquelles le produit est ELIGIBLE_A ;
  2. une candidate n'est retenue que si tous les contextes qu'elle EXIGE sont déclarés ;
  3. la plus petite `priorite` l'emporte.
Chaque réponse rend le chemin suivi (justification) et les sources à citer.
"""
from dataclasses import dataclass
from datetime import date

from neo4j import Driver

REQUETE_TVA = """
MATCH (p:Produit {ref: $ref})-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille)
CALL (p, f) {
    MATCH (ctx:Contexte)-[:IMPOSE]->(r:Regle) WHERE ctx.code IN $contextes
    RETURN r, "Contexte « " + ctx.libelle + " » : " + r.code + " s'impose" AS pourquoi
  UNION
    MATCH (f)<-[:S_APPLIQUE_A]-(r:Regle {type: 'tva'})
    WHERE all(x IN [(r)-[:EXIGE]->(c:Contexte) | c.code] WHERE x IN $contextes)
    RETURN r, "Famille « " + f.nom + " » : " + r.code + " s'applique" AS pourquoi
  UNION
    MATCH (p)-[e:ELIGIBLE_A]->(r:Regle)
    WHERE all(x IN [(r)-[:EXIGE]->(c:Contexte) | c.code] WHERE x IN $contextes)
    RETURN r, e.justification AS pourquoi
}
WITH p, r, pourquoi ORDER BY r.priorite LIMIT 1
RETURN r {.code, .taux_tva, .mention_obligatoire, .source_reglementaire, .source_referentiel,
          .conditions_non_verifiables} AS regle,
       pourquoi,
       [(r)-[:EXIGE]->(c:Contexte) | "Exige : " + c.libelle] AS exigences,
       [(p)-[n:NON_ELIGIBLE_A]->(:Regle) | n.justification] AS refus,
       p.source_referentiel AS source_produit
"""


@dataclass
class DecisionTva:
    """Réponse du graphe sur la TVA : la règle retenue, le chemin qui y mène et les sources à citer."""
    code: str
    taux_tva: float
    mention_obligatoire: str
    justification: list[str]
    sources: list[str]


def contextes_depuis(logement_plus_2ans: bool, local_pro: bool) -> set[str]:
    """Traduit les deux cases du formulaire de pré-devis en contexte du graphe."""
    if local_pro:
        return {"local_professionnel"}
    return {"logement_plus_2_ans" if logement_plus_2ans else "logement_moins_2_ans"}


def regle_tva(driver: Driver, ref_produit: str, contextes: set[str]) -> DecisionTva | None:
    """None si aucun contexte déclaré ne permet de trancher : le copilote doit alors demander, pas deviner."""
    existe, _, _ = driver.execute_query("MATCH (p:Produit {ref: $ref}) RETURN count(p) AS n", ref=ref_produit)
    if existe[0]["n"] == 0:
        raise KeyError(f"Produit inconnu du référentiel : {ref_produit}")
    records, _, _ = driver.execute_query(REQUETE_TVA, ref=ref_produit, contextes=sorted(contextes))
    if not records:
        return None
    rec = records[0]
    r = rec["regle"]
    justification = [rec["pourquoi"], *rec["exigences"], *rec["refus"]]
    justification += [f"À vérifier : {c}" for c in r["conditions_non_verifiables"] or []]
    sources = [f"{r['code']} · {r['source_reglementaire']}", r["source_referentiel"], rec["source_produit"]]
    return DecisionTva(r["code"], r["taux_tva"], r["mention_obligatoire"], justification, sources)


def majorations_pour(driver: Driver, contraintes: set[str]) -> list[dict]:
    """Règles de majoration de pose déclenchées par les contraintes du chantier (étage sans ascenseur, accès
    difficile…).
    """
    records, _, _ = driver.execute_query("""
        MATCH (c:Contrainte)-[:DECLENCHE]->(r:Regle) WHERE c.code IN $contraintes
        RETURN r.code AS code, r.majoration_pose_pct AS majoration_pose_pct, c.libelle AS contrainte,
               r.mention_obligatoire AS mention_obligatoire, r.source_reglementaire AS source_reglementaire
        ORDER BY code""", contraintes=sorted(contraintes))
    return [dict(r) for r in records]


def catalogue(driver: Driver) -> list[dict]:
    """Liste courte des produits, pour retrouver une référence à partir d'une description (« la baie alu »)."""
    records, _, _ = driver.execute_query("""
        MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille),
              (p)-[:FOURNI_PAR]->(fo:Fournisseur)
        RETURN p.ref AS ref, p.designation AS designation, c.nom AS categorie, f.nom AS famille,
               fo.nom AS fournisseur
        ORDER BY ref""")
    return [dict(r) for r in records]


_ACCORD = """
    a {.remise_pct, .note, actif_excel: a.actif, date_fin: toString(a.date_fin),
       en_vigueur: a.actif AND a.date_fin >= $jour,
       jours_restants: duration.inDays($jour, a.date_fin).days, source: a.source_referentiel}
"""


def fiche_produit(driver: Driver, ref_produit: str, aujourdhui: date) -> dict:
    """Tout ce que le graphe sait d'un produit : caractéristiques, éligibilités RGE avec leur justification, accord
    du fournisseur et sources.
    """
    records, _, _ = driver.execute_query(f"""
        MATCH (p:Produit {{ref: $ref}})-[:APPARTIENT_A]->(c:Categorie)-[:FAIT_PARTIE_DE]->(f:Famille),
              (p)-[:FOURNI_PAR]->(fo:Fournisseur)
        OPTIONAL MATCH (fo)-[:A_NEGOCIE]->(a:Accord)
        RETURN p {{.ref, .designation, .dimensions, .prix_achat_ht, .coef_marge, .prix_vente_base_ht,
                  .temps_pose_h, .taux_horaire_pose_ht, .grandeur_thermique, .coef_thermique,
                  .source_catalogue, categorie: c.nom, famille: f.nom, fournisseur: fo.nom}} AS produit,
               [(p)-[e:ELIGIBLE_A|NON_ELIGIBLE_A]->(r:Regle) |
                  {{regle: r.code, eligible: type(e) = 'ELIGIBLE_A', justification: e.justification,
                   reserves: coalesce(e.reserves, [])}}] AS eligibilites,
               CASE WHEN a IS NULL THEN null ELSE {_ACCORD} END AS accord,
               p.source_referentiel AS source""", ref=ref_produit, jour=aujourdhui)
    if not records:
        raise KeyError(f"Produit inconnu du référentiel : {ref_produit}")
    r = records[0]
    sources = [r["source"]]
    if r["produit"]["source_catalogue"]:
        sources.append(r["produit"]["source_catalogue"])
    if r["accord"]:
        sources.append(r["accord"]["source"])
    return {"produit": r["produit"], "eligibilites": r["eligibilites"], "accord": r["accord"], "sources": sources}


def accords(driver: Driver, aujourdhui: date) -> list[dict]:
    """Accords fournisseurs. `en_vigueur` = actif dans l'Excel ET date de fin non dépassée à `aujourdhui`."""
    records, _, _ = driver.execute_query(f"""
        MATCH (fo:Fournisseur)-[:A_NEGOCIE]->(a:Accord)
        RETURN fo.nom AS fournisseur, {_ACCORD} AS accord
        ORDER BY fournisseur""", jour=aujourdhui)
    return [{"fournisseur": r["fournisseur"], **r["accord"]} for r in records]


def regle(driver: Driver, code: str) -> dict:
    """Une règle et tout son voisinage : familles visées, contextes exigés, qui l'impose ou la déclenche, et sa
    règle de repli.
    """
    records, _, _ = driver.execute_query("""
        MATCH (r:Regle {code: $code})
        RETURN r {.code, .libelle, .type, .condition, .seuil_texte, .taux_tva, .majoration_pose_pct,
                  .mention_obligatoire, .source_reglementaire, .source_referentiel, .conditions_non_verifiables,
                  familles: [(r)-[:S_APPLIQUE_A]->(f:Famille) | f.nom],
                  exige: [(r)-[x:EXIGE]->(c:Contexte) | {contexte: c.libelle, origine: x.origine}],
                  imposee_par: [(c:Contexte)-[:IMPOSE]->(r) | c.libelle],
                  declenchee_par: [(c:Contrainte)-[:DECLENCHE]->(r) | c.libelle],
                  sinon: [(r)-[:SINON]->(s:Regle) | s.code]} AS regle""", code=code)
    if not records:
        raise KeyError(f"Règle inconnue du référentiel : {code}")
    return records[0]["regle"]
