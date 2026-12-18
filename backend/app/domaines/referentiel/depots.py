"""Accès à la base pour le référentiel : produits, fournisseurs, accords et règles."""
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from ...models import Accord, DevisLigne, FactureLigne, Fournisseur, Produit, Regle
from ...socle.depot import Depot
from ...socle.erreurs import DonneeInvalide


class DepotProduits(Depot[Produit]):
    modele = Produit
    libelle = "Produit"

    def lister(self, categorie: str | None = None) -> list[Produit]:
        """Produits triés par référence, éventuellement filtrés par catégorie (recherche partielle, sans casse)."""
        q = select(Produit).options(joinedload(Produit.fournisseur)).order_by(Produit.ref)
        if categorie:
            q = q.where(Produit.categorie.ilike(f"%{categorie}%"))
        return list(self.db.scalars(q).unique())

    def par_ref(self) -> dict[str, Produit]:
        """Tous les produits, indexés par référence."""
        return {p.ref: p for p in self.db.scalars(select(Produit))}

    def nombre_par_fournisseur(self) -> dict[int, int]:
        """Nombre de produits par fournisseur (identifiant -> nombre)."""
        return dict(self.db.execute(select(Produit.fournisseur_id, func.count()).group_by(Produit.fournisseur_id)).all())

    def utilisations(self, ref: str) -> tuple[int, int]:
        """(lignes de devis, lignes de facture) qui citent ce produit."""
        nb_devis = self.db.scalar(select(func.count()).select_from(DevisLigne).where(DevisLigne.produit_ref == ref))
        nb_factures = self.db.scalar(
            select(func.count()).select_from(FactureLigne).where(FactureLigne.produit_ref_canonique == ref))
        return nb_devis or 0, nb_factures or 0


class DepotFournisseurs(Depot[Fournisseur]):
    modele = Fournisseur
    libelle = "Fournisseur"

    def par_nom(self, nom: str) -> Fournisseur:
        """Le fournisseur de ce nom exact ; un nom inconnu est une donnée invalide (422)."""
        f = self.db.scalar(select(Fournisseur).where(Fournisseur.nom == nom))
        if not f:
            raise DonneeInvalide(f"Fournisseur inconnu : {nom}")
        return f

    def chercher_nom(self, nom: str) -> Fournisseur | None:
        """Recherche insensible à la casse (noms lus sur une facture)."""
        return self.db.scalar(select(Fournisseur).where(Fournisseur.nom.ilike(nom)))

    def noms(self) -> list[str]:
        """Noms de tous les fournisseurs, par ordre alphabétique."""
        return list(self.db.scalars(select(Fournisseur.nom).order_by(Fournisseur.nom)))


class DepotAccords(Depot[Accord]):
    modele = Accord
    libelle = "Accord"

    def tous(self) -> list[Accord]:
        """Tous les accords avec leur fournisseur."""
        return list(self.db.scalars(select(Accord).options(joinedload(Accord.fournisseur))).unique())

    def du_fournisseur(self, fournisseur_id: int) -> list[Accord]:
        """Les accords d'un fournisseur."""
        return list(self.db.scalars(select(Accord).where(Accord.fournisseur_id == fournisseur_id)))


class DepotRegles(Depot[Regle]):
    modele = Regle
    libelle = "Règle"

    def toutes(self) -> list[Regle]:
        """Toutes les règles, triées par code."""
        return list(self.db.scalars(select(Regle).order_by(Regle.code)))

    def par_code(self) -> dict[str, Regle]:
        """Toutes les règles, indexées par code (forme utilisée par le moteur de chiffrage)."""
        return {r.code: r for r in self.toutes()}
