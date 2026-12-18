"""Catalogue et accords modifiables par Bruno. La base fait foi ; chaque modification resynchronise le graphe
du copilote dans la même transaction (voir SynchroGraphe.enregistrer)."""
from datetime import date

from sqlalchemy.orm import Session

from ... import schemas
from ...engine.alerts import accord_en_vigueur
from ...graph.ontologie import FAMILLE_PAR_CATEGORIE
from ...graph.synchro import SynchroGraphe
from ...models import Produit
from ...socle.erreurs import Conflit
from .depots import DepotAccords, DepotFournisseurs, DepotProduits, DepotRegles

CHAMPS_PRODUIT = ("categorie", "designation", "dimensions", "prix_achat_ht", "coef_marge", "temps_pose_h",
                  "taux_horaire_pose", "uw", "source")


def produit_out(p: Produit) -> schemas.ProduitOut:
    """Produit au format de l'API, avec le nom de son fournisseur."""
    return schemas.ProduitOut(**{c: getattr(p, c) for c in ("ref", *CHAMPS_PRODUIT)}, fournisseur=p.fournisseur.nom)


class ServiceCatalogue:
    """Règles du catalogue modifiable par Bruno. Chaque écriture passe par `synchro.enregistrer` : si le graphe ne
    suit pas, rien n'est enregistré.
    """
    def __init__(self, db: Session, synchro: SynchroGraphe):
        self.db = db
        self.synchro = synchro
        self.produits = DepotProduits(db)
        self.fournisseurs = DepotFournisseurs(db)
        self.regles = DepotRegles(db)

    def lister(self, categorie: str | None = None) -> list[schemas.ProduitOut]:
        """Catalogue, éventuellement filtré par catégorie."""
        return [produit_out(p) for p in self.produits.lister(categorie)]

    def lister_regles(self):
        """Règles du référentiel, triées par code."""
        return self.regles.toutes()

    def choix(self) -> schemas.ChoixReferentielOut:
        """Listes du formulaire produit : catégories connues de l'ontologie et fournisseurs du référentiel."""
        return schemas.ChoixReferentielOut(categories=list(FAMILLE_PAR_CATEGORIE), fournisseurs=self.fournisseurs.noms())

    def ajouter(self, entree: schemas.ProduitIn) -> schemas.ProduitOut:
        """Ajoute un produit ; une référence déjà prise est refusée (409)."""
        if self.produits.trouver(entree.ref):
            raise Conflit(f"La référence {entree.ref} existe déjà.")
        p = Produit(ref=entree.ref)
        self._appliquer(p, entree)  # rempli avant d'entrer dans la session : pas d'écriture d'un produit incomplet
        self.produits.ajouter(p)
        self.synchro.enregistrer(self.db, self.synchro.produits)
        return produit_out(p)

    def modifier(self, ref: str, entree: schemas.ProduitMaj) -> schemas.ProduitOut:
        """Modifie un produit et resynchronise le graphe."""
        p = self.produits.obtenir(ref)
        self._appliquer(p, entree)
        self.synchro.enregistrer(self.db, self.synchro.produits)
        return produit_out(p)

    def supprimer(self, ref: str) -> None:
        """Refusé si le produit figure dans un devis ou une facture : on le modifie plutôt (traçabilité)."""
        p = self.produits.obtenir(ref)
        nb_devis, nb_factures = self.produits.utilisations(ref)
        if nb_devis or nb_factures:
            raise Conflit(f"{ref} figure dans {nb_devis} ligne(s) de devis et {nb_factures} ligne(s) de facture : "
                          "modifiez-le plutôt que de le supprimer.")
        self.produits.supprimer(p)
        self.synchro.enregistrer(self.db, self.synchro.produits)

    def _appliquer(self, p: Produit, entree: schemas.ProduitMaj) -> None:
        p.fournisseur = self.fournisseurs.par_nom(entree.fournisseur)
        for champ in CHAMPS_PRODUIT:
            setattr(p, champ, getattr(entree, champ))


class ServiceAccords:
    """Règles des accords fournisseurs. Comme le catalogue, chaque modification resynchronise le graphe."""
    def __init__(self, db: Session, synchro: SynchroGraphe):
        self.db = db
        self.synchro = synchro
        self.accords = DepotAccords(db)
        self.produits = DepotProduits(db)

    def lister(self, jour: date) -> list[schemas.AccordOut]:
        """La remise n'est affichée que si l'accord est en vigueur à la date donnée."""
        nb_produits = self.produits.nombre_par_fournisseur()
        return [
            schemas.AccordOut(
                id=a.id, accord_actif=a.accord_actif, fournisseur=a.fournisseur.nom, actif=accord_en_vigueur(a, jour),
                remise_pct=a.remise_pct if accord_en_vigueur(a, jour) else 0,
                date_fin=a.date_fin, produits=nb_produits.get(a.fournisseur_id, 0), note=a.note,
            )
            for a in self.accords.tous()
        ]

    def modifier(self, id: int, entree: schemas.AccordIn) -> schemas.AccordModifieOut:
        """Renégociation : remise, échéance et note ; le graphe du copilote suit."""
        a = self.accords.obtenir(id)
        a.accord_actif, a.remise_pct, a.date_fin = entree.accord_actif, entree.remise_pct, entree.date_fin
        a.note = (entree.note or "").strip() or None
        self.synchro.enregistrer(self.db, self.synchro.accords)
        return schemas.AccordModifieOut(id=a.id, fournisseur=a.fournisseur.nom, accord_actif=a.accord_actif,
                                        remise_pct=a.remise_pct, date_fin=a.date_fin, note=a.note)
