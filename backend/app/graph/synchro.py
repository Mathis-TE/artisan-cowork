"""Synchronisation base -> graphe du copilote. La base fait foi ; le graphe suit dans la même requête.

`enregistrer` garantit que la base et le graphe ne divergent jamais : graphe d'abord, commit ensuite ;
si le graphe échoue, la modification est annulée.
"""
import logging
from collections.abc import Callable

from neo4j import Driver
from sqlalchemy.orm import Session

from ..socle.erreurs import ServiceIndisponible
from .accords import synchroniser_accords
from .produits import synchroniser_produits

log = logging.getLogger(__name__)


class SynchroGraphe:
    """Garde le graphe du copilote aligné sur la base, qui fait foi. Utilisée par les services du référentiel à
    chaque modification, et au démarrage de l'API.
    """
    def __init__(self, driver: Driver):
        self.driver = driver

    def produits(self, db: Session) -> int:
        """Réaligne les produits du graphe sur la base."""
        return synchroniser_produits(self.driver, db)

    def accords(self, db: Session) -> int:
        """Réaligne les accords fournisseurs du graphe sur la base."""
        return synchroniser_accords(self.driver, db)

    def enregistrer(self, db: Session, synchroniser: Callable[[Session], object]) -> None:
        """Valide la transaction en cours après avoir aligné le graphe (ex. `synchro.enregistrer(db, synchro.produits)`)."""
        db.flush()
        try:
            synchroniser(db)
        except Exception as e:
            db.rollback()
            log.warning("Synchronisation du graphe impossible : %s", e)
            raise ServiceIndisponible("Graphe indisponible : modification annulée, réessayez.") from e
        db.commit()

    def au_demarrage(self, db: Session) -> bool:
        """Rattrape un graphe rechargé depuis l'Excel. Neo4j absent : l'API démarre quand même (renvoie False)."""
        try:
            n = self.produits(db)
            self.accords(db)
        except Exception as e:
            log.warning("Catalogue non synchronisé dans le graphe au démarrage : %s", e)
            return False
        log.info("Catalogue synchronisé dans le graphe : %d produits.", n)
        return True
