"""Questions posées au graphe : quelle TVA pour ce produit dans ce contexte, quelles majorations pour ces contraintes.

La décision suit uniquement les relations du graphe :
  1. les règles candidates sont celles qu'un contexte IMPOSE, celles de TVA qui S_APPLIQUE_A la famille
     du produit, et les règles RGE auxquelles le produit est ELIGIBLE_A ;
  2. une candidate n'est retenue que si tous les contextes qu'elle EXIGE sont déclarés ;
  3. la plus petite `priorite` l'emporte.
Chaque réponse rend le chemin suivi (justification) et les sources à citer.
"""
from dataclasses import dataclass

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
    records, _, _ = driver.execute_query("""
        MATCH (c:Contrainte)-[:DECLENCHE]->(r:Regle) WHERE c.code IN $contraintes
        RETURN r.code AS code, r.majoration_pose_pct AS majoration_pose_pct, c.libelle AS contrainte,
               r.mention_obligatoire AS mention_obligatoire, r.source_reglementaire AS source_reglementaire
        ORDER BY code""", contraintes=sorted(contraintes))
    return [dict(r) for r in records]
