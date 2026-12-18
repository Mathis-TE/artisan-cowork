"""Relations calculées à partir du graphe lui-même : quel produit remplit le critère de quelle règle RGE.

À relancer après tout changement d'un produit ou d'un seuil (le chargeur le fait à chaque chargement).
Le seuil vient de la règle (seuil_grandeur, seuil_operateur, seuil_valeur), la mesure du produit
(grandeur_thermique, coef_thermique) : aucune valeur n'est écrite ici.
"""
from neo4j import Driver

REQUETE = """
MATCH (p:Produit)-[:APPARTIENT_A]->(:Categorie)-[:FAIT_PARTIE_DE]->(:Famille)
      <-[:S_APPLIQUE_A]-(r:Regle {type: 'eligibilite_rge'})
WITH p, r,
     p.grandeur_thermique + ' = ' + toString(p.coef_thermique) AS mesure,
     CASE
       WHEN p.coef_thermique IS NULL OR p.grandeur_thermique <> r.seuil_grandeur THEN null
       WHEN r.seuil_operateur = '<=' THEN p.coef_thermique <= r.seuil_valeur
       WHEN r.seuil_operateur = '<'  THEN p.coef_thermique <  r.seuil_valeur
       WHEN r.seuil_operateur = '>=' THEN p.coef_thermique >= r.seuil_valeur
       WHEN r.seuil_operateur = '>'  THEN p.coef_thermique >  r.seuil_valeur
     END AS respecte
FOREACH (_ IN CASE WHEN respecte THEN [1] ELSE [] END |
  MERGE (p)-[e:ELIGIBLE_A]->(r)
  SET e.grandeur = p.grandeur_thermique, e.valeur = p.coef_thermique, e.seuil = r.seuil_texte,
      e.justification = p.ref + ' : ' + mesure + ' respecte le seuil ' + r.seuil_texte + ' de ' + r.code,
      e.reserves = r.conditions_non_verifiables)
FOREACH (_ IN CASE WHEN respecte THEN [] ELSE [1] END |
  MERGE (p)-[n:NON_ELIGIBLE_A]->(r)
  SET n.grandeur = p.grandeur_thermique, n.valeur = p.coef_thermique, n.seuil = r.seuil_texte,
      n.justification = p.ref + ' : ' + coalesce(mesure, 'performance thermique inconnue')
                        + ' ne respecte pas le seuil ' + r.seuil_texte + ' de ' + r.code)
"""


def deriver_eligibilites(driver: Driver) -> None:
    """Recalcule toutes les relations ELIGIBLE_A et NON_ELIGIBLE_A entre produits et règles RGE. Chacune porte sa
    justification en clair, que le copilote cite dans ses réponses.
    """
    driver.execute_query("MATCH (:Produit)-[e:ELIGIBLE_A|NON_ELIGIBLE_A]->(:Regle) DELETE e")
    driver.execute_query(REQUETE)
