"""Dépôt de base : tout accès à la base d'un domaine passe par son dépôt (une classe par agrégat)."""
from typing import Any, Generic, TypeVar

from sqlalchemy.orm import Session

from .erreurs import Introuvable

T = TypeVar("T")


class Depot(Generic[T]):
    """Lecture et écriture d'un modèle SQLAlchemy. Les sous-classes ajoutent leurs requêtes métier.

    `modele` est la classe SQLAlchemy, `libelle` le nom affiché dans les messages (« Devis », « Affaire »…).
    Le dépôt n'appelle jamais commit : c'est le service qui décide de la fin de la transaction.
    """

    modele: type[T]
    libelle: str

    def __init__(self, db: Session):
        self.db = db

    def trouver(self, cle: Any) -> T | None:
        """L'objet de clé primaire `cle`, ou None."""
        return self.db.get(self.modele, cle)

    def obtenir(self, cle: Any) -> T:
        """Comme trouver, mais l'absence est une erreur métier (404)."""
        objet = self.trouver(cle)
        if objet is None:
            raise Introuvable(f"{self.libelle} introuvable : {cle}")
        return objet

    def ajouter(self, objet: T) -> T:
        """Ajoute l'objet à la session ; il sera écrit au commit du service."""
        self.db.add(objet)
        return objet

    def supprimer(self, objet: T) -> None:
        """Marque l'objet pour suppression ; effective au commit du service."""
        self.db.delete(objet)
