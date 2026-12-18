"""Accès à la base pour les factures fournisseurs."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ...models import FactureFournisseur
from ...socle.depot import Depot


class DepotFactures(Depot[FactureFournisseur]):
    modele = FactureFournisseur
    libelle = "Facture"

    def toutes(self) -> list[FactureFournisseur]:
        """Les plus récentes d'abord, avec leurs lignes."""
        return list(self.db.scalars(select(FactureFournisseur).options(selectinload(FactureFournisseur.lignes))
                                    .order_by(FactureFournisseur.date_facture.desc(), FactureFournisseur.id.desc())))

    def par_numero(self, numero: str) -> FactureFournisseur | None:
        """La facture portant ce numéro, ou None : un même scan relu met à jour la facture au lieu de la doubler."""
        return self.db.scalar(select(FactureFournisseur).where(FactureFournisseur.numero_facture == numero))
