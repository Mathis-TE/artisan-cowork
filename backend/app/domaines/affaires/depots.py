"""Accès à la base pour les affaires, les clients et les notes."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ...models import Affaire, Client, Note
from ...socle.depot import Depot


class DepotAffaires(Depot[Affaire]):
    modele = Affaire
    libelle = "Affaire"

    def toutes(self) -> list[Affaire]:
        """Les plus récentes d'abord, avec client, notes et devis (affichage du pipeline)."""
        q = (select(Affaire).options(selectinload(Affaire.client), selectinload(Affaire.notes),
                                     selectinload(Affaire.devis))
             .order_by(Affaire.cree_le.desc(), Affaire.id.desc()))
        return list(self.db.scalars(q))


class DepotClients(Depot[Client]):
    modele = Client
    libelle = "Client"

    def par_nom(self, nom: str) -> Client | None:
        """Le client portant exactement ce nom, ou None (le nom est unique)."""
        return self.db.scalar(select(Client).where(Client.nom == nom))


class DepotNotes(Depot[Note]):
    modele = Note
    libelle = "Note"
