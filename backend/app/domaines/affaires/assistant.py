"""Devis assisté : des notes de chantier au pré-devis chiffré par le moteur.

Le LLM n'intervient que dans l'extraction (produits, quantités, contexte, chacun justifié par la note).
Les montants et les taux viennent toujours de MoteurChiffrage (moteur déterministe). Si l'âge du logement
ou l'usage professionnel reste inconnu, aucune TVA n'est donnée : la question est posée à Bruno.
"""
from datetime import date
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy.orm import Session

from ... import schemas
from ...copilote.extraction_notes import (QUESTION_LOCAL_PRO, QUESTION_LOGEMENT, Appelant, Extraction,
                                          appelant_depuis_chat, extraire, recontroler)
from ...models import CHAMPS_CONTEXTE, Affaire, Note
from ...socle.erreurs import Conflit, DonneeInvalide
from ..devis.chiffrage import MoteurChiffrage
from ..devis.service import ServiceDevis
from ..referentiel.depots import DepotProduits
from .depots import DepotAffaires
from .service import appliquer_contexte

ALERTE_SECOURS = "Copilote indisponible : extraction simplifiée, vérifiez chaque ligne."
QUESTIONS_TVA = {"logement_plus_2ans": QUESTION_LOGEMENT, "local_pro": QUESTION_LOCAL_PRO}
# Faits booléens lus dans la note (FaitExtrait) ; etage est un entier, annee_construction n'est pas extraite.
FAITS = ("logement_plus_2ans", "local_pro", "sans_ascenseur", "acces_difficile", "zone_abf", "depose_integrale")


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
    """Codes de majoration de pose déduits du contexte du chantier : étage (2e ou plus) sans ascenseur ou accès
    difficile, zone ABF, dépose intégrale.
    """
    codes = []
    if (c["sans_ascenseur"] and (c["etage"] or 0) >= 2) or c["acces_difficile"]:
        codes.append("MAJ-CHNT-ACCES-08")
    if c["zone_abf"]:
        codes.append("MAJ-CHNT-CENTRE-09")
    if c["depose_integrale"]:
        codes.append("MAJ-CHNT-DEPOSE-07")
    return codes


class AssistantDevis:
    """Prépare le brouillon (le copilote lit, le moteur chiffre) puis émet le devis que Bruno a vérifié.

    `chat` est le modèle du copilote, ou None s'il n'est pas configuré : l'extraction bascule alors sur le repli.
    """

    def __init__(self, db: Session, chat=None):
        self.db = db
        self.chat = chat
        self.affaires = DepotAffaires(db)
        self.produits = DepotProduits(db)
        self.moteur = MoteurChiffrage(db)
        self.devis = ServiceDevis(db)

    def brouillon(self, affaire_id: int, entree: schemas.BrouillonIn, jour: date,
                  copilote: bool = True) -> schemas.BrouillonOut:
        """Les réponses de Bruno sont d'abord enregistrées dans l'affaire, puis le brouillon est construit."""
        a = self.affaires.obtenir(affaire_id)
        notes = self.notes_choisies(a, entree.notes_ids)
        if entree.reponses:
            appliquer_contexte(a, entree.reponses)
            self.db.commit()
        appeler = appelant_depuis_chat(self.chat) if self.chat is not None and copilote else None
        try:
            return self.construire(a, notes, entree.complement, appeler, jour, entree.extraction)
        except ValidationError as e:
            raise DonneeInvalide("Extraction précédente illisible : régénérez le devis.") from e

    def emettre(self, affaire_id: int, entree: schemas.DevisAffaireIn):
        """Bruno a tout vérifié : devis chiffré par le moteur, validé, rattaché à l'affaire et à ses notes, envoyé."""
        a = self.affaires.obtenir(affaire_id)
        notes = self.notes_choisies(a, entree.notes_ids)
        appliquer_contexte(a, entree.contexte)
        if a.logement_plus_2ans is None or a.local_pro is None:
            self.db.rollback()
            raise Conflit("Contexte TVA incomplet : répondez aux questions avant de valider.")
        pre_devis = entree.pre_devis.model_copy(update={"logement_plus_2ans": a.logement_plus_2ans,
                                                        "local_pro": a.local_pro})
        return self.devis.emettre_pour_affaire(a, notes, schemas.DevisCreate(
            client=a.client.nom, ville=a.ville, objet=entree.objet or a.titre, pre_devis=pre_devis))

    @staticmethod
    def notes_choisies(a: Affaire, ids: list[int] | None) -> list[Note]:
        """Absent : toutes les notes de l'affaire ; une liste vide veut dire « aucune »."""
        if ids is None:
            return list(a.notes)
        a_moi = {n.id: n for n in a.notes}
        etrangeres = [i for i in ids if i not in a_moi]
        if etrangeres:
            raise DonneeInvalide(f"Notes absentes de cette affaire : {', '.join(map(str, etrangeres))}")
        return [a_moi[i] for i in ids]

    def catalogue_compact(self) -> list[dict]:
        """Le catalogue réduit à ce dont le LLM a besoin pour reconnaître un produit (référence, désignation,
        catégorie).
        """
        return [{"ref": p.ref, "designation": p.designation, "categorie": p.categorie} for p in self.produits.lister()]

    def construire(self, affaire: Affaire, notes: list[Note], complement: str,
                   appeler: Appelant | None, jour: date, precedente: dict | None = None) -> schemas.BrouillonOut:
        """Construit le brouillon de devis présenté à Bruno.

        Étapes : extraction des notes (ou reprise de l'extraction précédente), contexte final, questions qui
        bloquent la TVA, chiffrage par le moteur, puis sources affichées. Tant que l'âge du logement ou l'usage
        professionnel est inconnu, la TVA est masquée (« À CONFIRMER ») au lieu d'être supposée.
        """
        textes = [n.texte for n in notes] + ([complement.strip()] if complement.strip() else [])
        catalogue = self.catalogue_compact()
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
                lignes=[schemas.LigneIn(ref_produit=l.ref, quantite=l.quantite, pu_vente_ht=l.pu_vente_ht,
                                        temps_pose_h=l.temps_pose_h) for l in e.lignes],
                majorations_chantier=majorations_chantier(contexte),
                logement_plus_2ans=bool(contexte["logement_plus_2ans"]), local_pro=bool(contexte["local_pro"]),
            )
            chiffrage = self.moteur.chiffrer(pre_devis_in, jour)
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
                       + [f"Règle {c}" for c in sorted(regles)] + sources
                       + [f"Modifié par Bruno : {l.ref}" for l in e.lignes
                          if l.manuelle or l.pu_vente_ht is not None or l.temps_pose_h is not None])
            alertes += chiffrage.alertes

        return schemas.BrouillonOut(
            extraction=e.model_dump(mode="json"), contexte=contexte, justifications=justifs, questions_contexte=questions_contexte,
            points_a_verifier=points, a_chiffrer_plus_tard=e.a_chiffrer_plus_tard, pre_devis_in=pre_devis_in,
            chiffrage=chiffrage, tva_bloquee=tva_bloquee, alertes=alertes, sources=sources,
        )
