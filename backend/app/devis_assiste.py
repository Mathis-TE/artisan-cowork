"""Devis assisté : des notes de chantier au pré-devis chiffré par le moteur.

Le LLM n'intervient que dans l'extraction (produits, quantités, contexte, chacun justifié par la note).
Les montants et les taux viennent toujours de MoteurChiffrage (moteur déterministe). Si l'âge du logement
ou l'usage professionnel reste inconnu, aucune TVA n'est donnée : la question est posée à Bruno.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas
from .copilote.extraction_notes import (QUESTION_LOCAL_PRO, QUESTION_LOGEMENT, Appelant, Extraction, extraire,
                                        recontroler)
from .models import CHAMPS_CONTEXTE, Affaire, Note, Produit
from .domaines.devis.chiffrage import MoteurChiffrage

ALERTE_SECOURS = "Copilote indisponible : extraction simplifiée, vérifiez chaque ligne."
QUESTIONS_TVA = {"logement_plus_2ans": QUESTION_LOGEMENT, "local_pro": QUESTION_LOCAL_PRO}
# Faits booléens lus dans la note (FaitExtrait) ; etage est un entier, annee_construction n'est pas extraite.
FAITS = ("logement_plus_2ans", "local_pro", "sans_ascenseur", "acces_difficile", "zone_abf", "depose_integrale")


def catalogue_compact(db: Session) -> list[dict]:
    return [{"ref": p.ref, "designation": p.designation, "categorie": p.categorie}
            for p in db.scalars(select(Produit).order_by(Produit.ref))]


def contexte_final(affaire: Affaire, e: Extraction) -> tuple[dict, dict]:
    """Ce que Bruno a enregistré dans l'affaire l'emporte ; sinon ce que dit la note. Renvoie (valeurs, justifications)."""
    valeurs, justifs = {}, {}
    for champ in CHAMPS_CONTEXTE:
        connu = getattr(affaire, champ)
        if connu is not None:
            valeurs[champ], justifs[champ] = connu, "Fiche de l'affaire"
        elif champ in FAITS and getattr(e, champ).valeur is not None:
            valeurs[champ], justifs[champ] = getattr(e, champ).valeur, getattr(e, champ).justification
        elif champ == "etage" and e.etage is not None:
            valeurs[champ], justifs[champ] = e.etage, "Note de chantier"
        else:
            valeurs[champ] = None
    return valeurs, justifs


def majorations_chantier(c: dict) -> list[str]:
    codes = []
    if (c["sans_ascenseur"] and (c["etage"] or 0) >= 2) or c["acces_difficile"]:
        codes.append("MAJ-CHNT-ACCES-08")
    if c["zone_abf"]:
        codes.append("MAJ-CHNT-CENTRE-09")
    if c["depose_integrale"]:
        codes.append("MAJ-CHNT-DEPOSE-07")
    return codes


def construire_brouillon(db: Session, affaire: Affaire, notes: list[Note], complement: str,
                         appeler: Appelant | None, jour: date, precedente: dict | None = None) -> schemas.BrouillonOut:
    textes = [n.texte for n in notes] + ([complement.strip()] if complement.strip() else [])
    catalogue = catalogue_compact(db)
    e = recontroler(precedente, catalogue) if precedente else extraire(textes, catalogue, appeler, jour.year)
    contexte, justifs = contexte_final(affaire, e)
    questions_contexte = [schemas.QuestionContexte(champ=c, question=q)
                          for c, q in QUESTIONS_TVA.items() if contexte[c] is None]
    points = [q for q in e.questions if q not in QUESTIONS_TVA.values()]
    tva_bloquee = bool(questions_contexte)
    alertes = [ALERTE_SECOURS] if e.methode == "secours" and appeler is not None and not precedente else []
    sources = [f"Note #{n.id} ({n.origine})" for n in notes]

    pre_devis_in = chiffrage = None
    if e.lignes:
        pre_devis_in = schemas.PreDevisIn(
            lignes=[schemas.LigneIn(ref_produit=l.ref, quantite=l.quantite) for l in e.lignes],
            majorations_chantier=majorations_chantier(contexte),
            logement_plus_2ans=bool(contexte["logement_plus_2ans"]), local_pro=bool(contexte["local_pro"]),
        )
        chiffrage = MoteurChiffrage(db).chiffrer(pre_devis_in, jour)
        if tva_bloquee:
            chiffrage = chiffrage.model_copy(update={
                "lignes": [l.model_copy(update={"taux_tva": Decimal(0), "code_regle_tva": "À CONFIRMER",
                                                "explication_tva": "Contexte du logement à préciser."})
                           for l in chiffrage.lignes],
                "tva": [], "total_ttc": chiffrage.total_ht, "mentions_obligatoires": [],
            })
        regles = {l.code_regle_tva for l in chiffrage.lignes if not tva_bloquee}
        regles |= {c for l in chiffrage.lignes for c in l.majorations}
        sources = ([f"Catalogue {l.ref_produit} : {l.source_catalogue}" for l in chiffrage.lignes]
                   + [f"Règle {c}" for c in sorted(regles)] + sources)
        alertes += chiffrage.alertes

    return schemas.BrouillonOut(
        extraction=e.model_dump(), contexte=contexte, justifications=justifs, questions_contexte=questions_contexte,
        points_a_verifier=points, a_chiffrer_plus_tard=e.a_chiffrer_plus_tard, pre_devis_in=pre_devis_in,
        chiffrage=chiffrage, tva_bloquee=tva_bloquee, alertes=alertes, sources=sources,
    )
