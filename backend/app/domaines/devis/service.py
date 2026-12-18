"""Cycle de vie d'un devis : brouillon chiffré, validation de Bruno, envoi, relances, signature ou perte."""
import json
import threading
from datetime import date

from sqlalchemy.orm import Session

from ... import schemas
from ...models import Affaire, Devis, Note
from ...socle.erreurs import Conflit
from ..affaires.cycle import CycleAffaire
from .chiffrage import MoteurChiffrage
from .depots import DepotDevis

# Une fois parti chez le client, un devis ne se modifie plus et ne se supprime plus (traçabilité).
STATUTS_ENVOYES = ("envoye", "en_attente", "relance", "signe")
TRANSITIONS_STATUT: dict[str, set[str]] = {
    "brouillon": {"envoye", "refuse"},
    "envoye": {"en_attente", "relance", "brouillon", "signe", "refuse"},
    "en_attente": {"envoye", "relance", "brouillon", "signe", "refuse"},
    "relance": {"relance", "brouillon", "signe", "refuse"},
    "signe": set(),
    "refuse": set(),
}


class Numerotation:
    """Numéros D{année}-{nnn} : le suivant du plus grand de l'année, jamais réattribué (même après suppression).

    Deux validations simultanées (double-clic, deux onglets) liraient le même « plus grand numéro » :
    l'attribution et l'enregistrement se font sous un verrou commun (l'API tourne dans un seul processus).
    """

    verrou = threading.Lock()
    PREMIER = 101

    def __init__(self, depot: DepotDevis):
        self.depot = depot

    def prochain(self, annee: int) -> str:
        """Numéro suivant pour l'année : le plus grand suffixe + 1, en commençant à D{année}-101."""
        prefixe = f"D{annee}-"
        suffixes = [int(n.removeprefix(prefixe)) for n in self.depot.numeros_de_l_annee(annee)
                    if n.removeprefix(prefixe).isdigit()]
        return f"{prefixe}{max(suffixes, default=self.PREMIER - 1) + 1:03d}"

    def enregistrer(self, d: Devis, remplir) -> Devis:
        """Attribue le numéro, laisse `remplir(d)` compléter le devis, puis enregistre — sous le verrou."""
        with self.verrou:
            d.numero, d.date_emission = self.prochain(date.today().year), date.today()
            with self.depot.db.no_autoflush:  # le chiffrage lit la base : pas d'écriture d'un devis incomplet
                remplir(d)
            self.depot.ajouter(d)
            self.depot.db.commit()
        return d


class ServiceDevis:
    """Règles du cycle de vie d'un devis.

    Trois garde-fous : aucun envoi sans validation de Bruno (`valide_par_bruno`), un devis modifié perd sa
    validation, et un devis parti chez le client ne se modifie plus et ne se supprime plus (traçabilité).
    """
    def __init__(self, db: Session):
        self.db = db
        self.devis = DepotDevis(db)
        self.moteur = MoteurChiffrage(db)
        self.numerotation = Numerotation(self.devis)
        self.cycle = CycleAffaire(db)

    # ---------- Lecture ----------
    def lister(self, statut: str | None = None) -> list[Devis]:
        """Devis du plus récent au plus ancien, éventuellement filtrés par statut."""
        return self.devis.lister(statut)

    def detail(self, numero: str) -> schemas.DevisDetailOut:
        """Devis complet pour le document client, avec les montants tels qu'enregistrés."""
        d = self.devis.detail(numero) or self.devis.obtenir(numero)
        return self.moteur.detailler(d)

    def chiffrer(self, entree: schemas.PreDevisIn, jour: date) -> schemas.PreDevisOut:
        """Calcul à blanc : rien n'est enregistré."""
        return self.moteur.chiffrer(entree, jour)

    # ---------- Écriture ----------
    def creer_brouillon(self, entree: schemas.DevisCreate) -> Devis:
        """Brouillon chiffré par le moteur ; il devra être validé par Bruno avant envoi."""
        d = Devis(statut="brouillon", attestation_tva="non_applicable")
        return self.numerotation.enregistrer(d, lambda d: self.moteur.appliquer(d, entree, date.today()))

    def emettre_pour_affaire(self, affaire: Affaire, notes: list[Note], entree: schemas.DevisCreate) -> Devis:
        """Devis assisté validé par Bruno : chiffré, rattaché à l'affaire et à ses notes, envoyé."""
        d = Devis(statut="envoye", attestation_tva="non_applicable", valide_par_bruno=True,
                  notes_ids=json.dumps([n.id for n in notes]))

        def remplir(d: Devis) -> None:
            self.moteur.appliquer(d, entree, date.today())
            d.affaire = affaire
            affaire.phase = "devis_envoye"

        return self.numerotation.enregistrer(d, remplir)

    def modifier(self, numero: str, entree: schemas.DevisCreate) -> Devis:
        """Rechiffre ; la validation de Bruno est retirée (un devis modifié doit être revalidé)."""
        d = self._modifiable(numero, "il ne se modifie plus. Créez un nouveau devis.")
        self.moteur.appliquer(d, entree, date.today())
        d.valide_par_bruno = False
        self.db.commit()
        return d

    def supprimer(self, numero: str) -> None:
        """Supprime un devis jamais envoyé (brouillon ou refusé)."""
        d = self._modifiable(numero, "il ne se supprime pas (traçabilité). Passez-le en « refusé ».")
        self.devis.supprimer(d)
        self.db.commit()

    def valider(self, numero: str) -> Devis:
        """Validation humaine par Bruno : garde-fou obligatoire avant tout envoi."""
        d = self.devis.obtenir(numero)
        d.valide_par_bruno = True
        self.db.commit()
        return d

    def changer_statut(self, numero: str, statut: str) -> Devis:
        """Change le statut en respectant TRANSITIONS_STATUT, puis aligne l'affaire (et crée les poses si le devis
        est signé).
        """
        d = self.devis.obtenir(numero)
        if statut in STATUTS_ENVOYES and not d.valide_par_bruno:
            raise Conflit("Devis non validé par Bruno : envoi bloqué (garde-fou).")
        if statut != d.statut and statut not in TRANSITIONS_STATUT.get(d.statut, set()):
            raise Conflit(f"Transition interdite : {d.statut} -> {statut}.")
        d.statut = statut
        if statut == "relance":
            d.nb_relances += 1
        self.cycle.apres_statut_devis(d)
        self.db.commit()
        return d

    def changer_attestation(self, numero: str, attestation: str) -> Devis:
        """Suivi de l'attestation de TVA réduite (reçue ou non du client)."""
        d = self.devis.obtenir(numero)
        if d.attestation_tva == "non_applicable" and attestation != "non_applicable":
            raise Conflit("Aucune ligne à TVA réduite : pas d'attestation à suivre sur ce devis.")
        d.attestation_tva = attestation
        self.db.commit()
        return d

    def _modifiable(self, numero: str, refus: str) -> Devis:
        d = self.devis.obtenir(numero)
        if d.statut in STATUTS_ENVOYES:
            raise Conflit(f"Devis {d.statut} : {refus}")
        return d
