"""Pipeline des affaires, fiches clients et notes de chantier (saisies, photo, vocal)."""
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import schemas
from ...ia.ocr import LecteurImage
from ...ia.transcription import Transcripteur
from ...models import CHAMPS_CONTEXTE, Affaire, Client, Note, PlanningPose
from ...socle.erreurs import Conflit
from ...socle.fichiers import AUDIOS, IMAGES, StockageFichiers
from .cycle import CycleAffaire, dernier_devis
from .depots import DepotAffaires, DepotClients, DepotNotes

# Un devis parti chez le client (envoyé, en attente, relancé, signé) est une pièce commerciale :
# l'affaire qui le porte ne se supprime pas (même règle que la suppression d'un devis).
STATUTS_BLOQUANTS = {"envoye": "envoyé", "en_attente": "en attente", "relance": "relancé", "signe": "signé"}


def affaire_out(a: Affaire) -> schemas.AffaireOut:
    """Affaire au format de l'API, avec le numéro, le statut et le total de son dernier devis."""
    dernier = dernier_devis(a)
    return schemas.AffaireOut(
        id=a.id, client_id=a.client_id, client_nom=a.client.nom, titre=a.titre, adresse=a.adresse, ville=a.ville,
        phase=a.phase, budget_ht=a.budget_ht, echeance=a.echeance, nb_notes=len(a.notes),
        devis_numero=dernier.numero if dernier else None, devis_statut=dernier.statut if dernier else None,
        devis_total_ht=dernier.total_ht if dernier else None,
        **{c: getattr(a, c) for c in CHAMPS_CONTEXTE},
    )


def appliquer_contexte(a: Affaire, entree: schemas.ContexteIn) -> None:
    """Un champ absent n'est pas modifié ; null le remet à « inconnu »."""
    for champ, valeur in entree.model_dump(exclude_unset=True).items():
        setattr(a, champ, valeur)


class ServiceAffaires:
    """Règles du pipeline des affaires et des fiches clients."""
    def __init__(self, db: Session):
        self.db = db
        self.affaires = DepotAffaires(db)
        self.clients = DepotClients(db)
        self.cycle = CycleAffaire(db)

    def lister(self) -> list[schemas.AffaireOut]:
        """Toutes les affaires, les plus récentes d'abord."""
        return [affaire_out(a) for a in self.affaires.toutes()]

    def creer(self, entree: schemas.AffaireIn) -> schemas.AffaireOut:
        """Le client est retrouvé par son nom, ou créé."""
        nom = entree.client_nom.strip()
        client = self.clients.par_nom(nom) or Client(nom=nom, type_client=entree.type_client)
        a = self.affaires.ajouter(Affaire(client=client, **entree.model_dump(exclude={"client_nom", "type_client"})))
        self.db.commit()
        return affaire_out(a)

    def detail(self, id: int) -> schemas.AffaireDetailOut:
        """Une affaire avec ses notes et ses devis, du plus ancien au plus récent."""
        a = self.affaires.obtenir(id)
        return schemas.AffaireDetailOut(
            **affaire_out(a).model_dump(), notes=[schemas.NoteOut.model_validate(n) for n in a.notes],
            devis=[schemas.DevisOut.model_validate(d) for d in sorted(a.devis, key=lambda d: d.numero)],
        )

    def changer_phase(self, id: int, phase: str) -> schemas.AffaireOut:
        """Signée ou perdue dans le pipeline : le dernier devis suit, une affaire signée arrive au planning."""
        a = self.affaires.obtenir(id)
        a.phase = phase
        self.cycle.apres_phase_affaire(a)
        self.db.commit()
        return affaire_out(a)

    def modifier_contexte(self, id: int, entree: schemas.ContexteIn) -> schemas.AffaireOut:
        """Enregistre le contexte du chantier saisi par Bruno."""
        a = self.affaires.obtenir(id)
        appliquer_contexte(a, entree)
        self.db.commit()
        return affaire_out(a)

    def supprimer(self, id: int) -> None:
        """Supprime l'affaire, ses notes, ses devis brouillon ou refusés et ses poses ; le client reste."""
        a = self.affaires.obtenir(id)
        for d in sorted(a.devis, key=lambda d: d.numero):
            if d.statut in STATUTS_BLOQUANTS:
                raise Conflit(f"Suppression refusée : le devis {d.numero} est {STATUTS_BLOQUANTS[d.statut]}.")
        for d in list(a.devis):
            self.db.delete(d)
        for p in self.db.scalars(select(PlanningPose).where(PlanningPose.affaire_id == a.id)):
            self.db.delete(p)
        a.client.affaires.remove(a)
        self.affaires.supprimer(a)
        self.db.commit()

    def detail_client(self, id: int) -> schemas.ClientDetailOut:
        """Fiche client et toutes ses affaires."""
        c = self.clients.obtenir(id)
        return schemas.ClientDetailOut(id=c.id, nom=c.nom, type_client=c.type_client, telephone=c.telephone,
                                       email=c.email, affaires=[affaire_out(a) for a in c.affaires])


class ServiceNotes:
    """Notes de chantier. Photo et vocal ne créent pas de note : le texte est proposé, Bruno le relit d'abord."""

    def __init__(self, db: Session, stockage: StockageFichiers, lecteur: LecteurImage, transcripteur: Transcripteur):
        self.db = db
        self.affaires = DepotAffaires(db)
        self.notes = DepotNotes(db)
        self.stockage = stockage
        self.lecteur = lecteur
        self.transcripteur = transcripteur

    def ajouter(self, affaire_id: int, entree: schemas.NoteIn) -> Note:
        """Ajoute une note à l'affaire. Pour une photo ou un vocal, `fichier` garde le nom de l'original."""
        a = self.affaires.obtenir(affaire_id)
        n = Note(origine=entree.origine, texte=entree.texte.strip(), fichier=entree.fichier)
        a.notes.append(n)
        self.db.commit()
        return n

    def modifier(self, id: int, texte: str) -> Note:
        """Remplace le texte d'une note."""
        n = self.notes.obtenir(id)
        n.texte = texte.strip()
        self.db.commit()
        return n

    def supprimer(self, id: int) -> None:
        """Supprime une note."""
        n = self.notes.obtenir(id)
        n.affaire.notes.remove(n)
        self.notes.supprimer(n)
        self.db.commit()

    async def lire_photo(self, affaire_id: int, fichier: UploadFile) -> schemas.TexteProposeOut:
        """Conserve la photo, puis renvoie le texte lu par OCR, sans créer de note."""
        self.affaires.obtenir(affaire_id)
        recu = await self.stockage.recevoir(fichier, IMAGES, max_mo=10)
        return schemas.TexteProposeOut(texte=self.lecteur.lire(recu.contenu, recu.mime), fichier=recu.nom)

    async def lire_vocal(self, affaire_id: int, fichier: UploadFile) -> schemas.TexteProposeOut:
        """Conserve le mémo vocal, puis renvoie sa transcription, sans créer de note."""
        self.affaires.obtenir(affaire_id)
        recu = await self.stockage.recevoir(fichier, AUDIOS, max_mo=25)
        texte = self.transcripteur.transcrire(recu.contenu, Path(recu.nom).name)
        return schemas.TexteProposeOut(texte=texte, fichier=recu.nom)
