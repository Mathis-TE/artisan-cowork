"""Facture fournisseur scannée : OCR -> lecture structurée par le copilote -> contrôle du calcul et des prix négociés
-> passage au journal des achats."""
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session

from ...engine.alerts import accord_en_vigueur
from ...ia.base import proteger
from ...ia.ocr import LecteurImage
from ...imports.metier import date_fr, normaliser_fournisseur_externe
from ...models import FactureFournisseur, FactureLigne, Fournisseur
from ...socle.erreurs import ServiceIndisponible
from ...socle.fichiers import IMAGES, StockageFichiers
from ..comptabilite.journal_achats import JournalAchats
from ..referentiel.depots import DepotAccords, DepotFournisseurs, DepotProduits
from .depots import DepotFactures
from .extraction import FactureExtraite, appelant_facture, calcul_juste, extraire_facture, ref_catalogue, statut_paiement


def facture_out(f: FactureFournisseur, pieces: dict[str, str]) -> dict[str, Any]:
    """Facture au format de l'API. `comptabilisee` dit si elle est dans le journal des achats, par l'export du
    cabinet ou par le scan.
    """
    return {"id": f.id, "fournisseur_nom": f.fournisseur_nom, "numero_facture": f.numero_facture,
            "date_facture": f.date_facture.isoformat(), "total_ht": float(f.total_ht or 0), "tva_20": float(f.tva_20 or 0),
            "total_ttc": float(f.total_ttc or 0), "statut_paiement": f.statut_paiement,
            "mention_manuscrite": f.mention_manuscrite, "chemin_scan": f.chemin_scan, "calcul_juste": f.calcul_juste,
            "ecart_accord_pct": f.ecart_accord_pct, "dans_compta": f.numero_facture.upper() in pieces,
            "comptabilisee": pieces.get(f.numero_facture.upper()),
            "lignes": [{"ref_fournisseur_brute": l.ref_fournisseur_brute, "produit_ref_canonique": l.produit_ref_canonique,
                        "designation": l.designation, "quantite": l.quantite, "pu_ht_facture": float(l.pu_ht_facture or 0),
                        "ecart_accord_ht": float(l.ecart_accord_ht) if l.ecart_accord_ht is not None else None}
                       for l in f.lignes]}


class ServiceFactures:
    """Lecture des factures scannées et contrôle des prix facturés."""
    def __init__(self, db: Session, stockage: StockageFichiers, lecteur: LecteurImage, chat=None):
        self.db = db
        self.factures = DepotFactures(db)
        self.fournisseurs = DepotFournisseurs(db)
        self.accords = DepotAccords(db)
        self.produits = DepotProduits(db)
        self.journal = JournalAchats(db)
        self.stockage = stockage
        self.lecteur = lecteur
        self.chat = chat

    def lister(self) -> list[dict[str, Any]]:
        """Factures scannées, les plus récentes d'abord."""
        pieces = self.journal.pieces()
        return [facture_out(f, pieces) for f in self.factures.toutes()]

    async def scanner(self, fichier: UploadFile) -> dict[str, Any]:
        """Lit une facture scannée de bout en bout : conserve l'image, OCR, structuration par le LLM, contrôles,
        enregistrement puis journal des achats.
        """
        if self.chat is None:
            raise ServiceIndisponible("Copilote non configuré : impossible de lire la facture.")
        recu = await self.stockage.recevoir(fichier, IMAGES, max_mo=10)
        texte = self.lecteur.lire(recu.contenu, recu.mime)
        extraite = proteger(extraire_facture, texte, appelant_facture(self.chat))
        facture = self.enregistrer(extraite, recu.nom)
        self.db.flush()
        self.journal.comptabiliser(facture)
        self.db.commit()
        return facture_out(facture, self.journal.pieces())

    def enregistrer(self, ex: FactureExtraite, chemin_scan: str) -> FactureFournisseur:
        """Crée la facture, ou la met à jour si ce numéro a déjà été scanné (pas de doublon)."""
        nom_fournisseur = normaliser_fournisseur_externe(ex.fournisseur)
        fournisseur = self.fournisseurs.chercher_nom(nom_fournisseur)
        lignes, ecarts = self._controler_lignes(ex, fournisseur)
        champs = dict(fournisseur_id=fournisseur.id if fournisseur else None, fournisseur_nom=nom_fournisseur,
                      date_facture=date_fr(ex.date_facture) or date.today(), total_ht=Decimal(str(ex.total_ht)),
                      tva_20=Decimal(str(ex.tva)), total_ttc=Decimal(str(ex.total_ttc)),
                      statut_paiement=statut_paiement(ex.mention_manuscrite), mention_manuscrite=ex.mention_manuscrite,
                      chemin_scan=chemin_scan, calcul_juste=calcul_juste(ex),
                      ecart_accord_pct=max(ecarts, key=abs) if ecarts else None)
        facture = self.factures.par_numero(ex.numero_facture)
        if facture:
            for k, v in champs.items():
                setattr(facture, k, v)
            facture.lignes = lignes
        else:
            facture = self.factures.ajouter(FactureFournisseur(numero_facture=ex.numero_facture, lignes=lignes, **champs))
        return facture

    def _controler_lignes(self, ex: FactureExtraite, fournisseur: Fournisseur | None) -> tuple[list[FactureLigne], list[float]]:
        """Relie chaque ligne au catalogue et mesure l'écart au prix d'achat négocié (remise de l'accord en vigueur)."""
        remise = self._remise_en_vigueur(fournisseur)
        produits = self.produits.par_ref()
        lignes, ecarts = [], []
        for l in ex.lignes:
            ref = ref_catalogue(l.ref_fournisseur_brute, set(produits))
            ecart = None
            if ref and l.pu_ht > 0:
                attendu = float(produits[ref].prix_achat_ht) * (1 - remise / 100)
                ecart = round(l.pu_ht - attendu, 2)
                ecarts.append(round((l.pu_ht / attendu - 1) * 100, 1))
            lignes.append(FactureLigne(ref_fournisseur_brute=l.ref_fournisseur_brute, produit_ref_canonique=ref,
                                       designation=l.designation, quantite=l.quantite,
                                       pu_ht_facture=Decimal(str(l.pu_ht)),
                                       ecart_accord_ht=Decimal(str(ecart)) if ecart is not None else None))
        return lignes, ecarts

    def _remise_en_vigueur(self, fournisseur: Fournisseur | None) -> float:
        remise = 0.0
        if fournisseur:
            for a in self.accords.du_fournisseur(fournisseur.id):
                if accord_en_vigueur(a, date.today()):
                    remise = float(a.remise_pct or 0)
        return remise
