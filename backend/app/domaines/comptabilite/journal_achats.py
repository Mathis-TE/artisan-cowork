"""Journal des achats (AC) : une facture scannée juste y est passée tant que le cabinet ne l'a pas saisie.

L'écriture du scan est mise à jour à chaque nouveau scan ; l'export du cabinet la remplace ensuite
(voir imports.metier.importer_csv_compta).
"""
from decimal import Decimal

from sqlalchemy.orm import Session

from ...models import FactureFournisseur, MouvementComptable
from .depots import DepotMouvements

SOURCE_SCAN = "scan"


class JournalAchats:
    """Passe les factures scannées au journal des achats, sans jamais doubler une écriture du cabinet."""
    def __init__(self, db: Session):
        self.mouvements = DepotMouvements(db)

    def pieces(self) -> dict[str, str]:
        """Pièce comptable -> « export » (saisie par le cabinet) ou « scan » (passée depuis une facture scannée)."""
        pieces: dict[str, str] = {}
        for m in self.mouvements.tous():
            if m.piece_ref:
                cle = m.piece_ref.strip().upper()
                if pieces.get(cle) != "export":
                    pieces[cle] = SOURCE_SCAN if m.source_import == SOURCE_SCAN else "export"
        return pieces

    def comptabiliser(self, f: FactureFournisseur) -> None:
        """Passe la facture au journal, sauf si le cabinet l'a déjà saisie ou si ses totaux sont faux."""
        ecritures = [m for m in self.mouvements.du_journal("AC")
                     if m.piece_ref.strip().upper() == f.numero_facture.upper()]
        if any(m.source_import != SOURCE_SCAN for m in ecritures):
            return
        for m in ecritures:
            self.mouvements.supprimer(m)
        if not f.calcul_juste:
            return
        ht, tva = Decimal(str(f.total_ht or 0)), Decimal(str(f.tva_20 or 0))
        self.mouvements.ajouter(MouvementComptable(
            sens="sortie", journal="AC", date_operation=f.date_facture,
            libelle=f"{f.fournisseur_nom} fact. {f.numero_facture} (scan)", client_ou_tiers=f.fournisseur_nom,
            piece_ref=f.numero_facture, montant_ht=ht, taux_tva=20.0, montant_tva=tva,
            montant_ttc=Decimal(str(f.total_ttc or 0)) or ht + tva, source_import=SOURCE_SCAN))
