"""Accès à la base pour les devis."""
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ...models import Devis, DevisLigne
from ...socle.depot import Depot


class DepotDevis(Depot[Devis]):
    """Un devis se désigne par son numéro (D2026-096), pas par son identifiant technique."""

    modele = Devis
    libelle = "Devis"

    def trouver(self, numero: str) -> Devis | None:
        """Le devis portant ce numéro, ou None."""
        return self.db.scalar(select(Devis).where(Devis.numero == numero))

    def detail(self, numero: str) -> Devis | None:
        """Le devis avec ses lignes et leurs produits, chargés en une requête (document client)."""
        return self.db.scalar(select(Devis).where(Devis.numero == numero)
                              .options(joinedload(Devis.lignes).joinedload(DevisLigne.produit)))

    def lister(self, statut: str | None = None) -> list[Devis]:
        """Devis du plus récent au plus ancien, éventuellement filtrés par statut."""
        q = select(Devis).order_by(Devis.date_emission.desc(), Devis.numero.desc())
        if statut:
            q = q.where(Devis.statut == statut)
        return list(self.db.scalars(q))

    def aux_statuts(self, statuts: tuple[str, ...]) -> list[Devis]:
        """Du plus ancien au plus récent."""
        return list(self.db.scalars(select(Devis).where(Devis.statut.in_(statuts)).order_by(Devis.date_emission)))

    def numeros_de_l_annee(self, annee: int) -> list[str]:
        """Numéros déjà attribués cette année, pour calculer le suivant."""
        return list(self.db.scalars(select(Devis.numero).where(Devis.numero.like(f"D{annee}-%"))))
