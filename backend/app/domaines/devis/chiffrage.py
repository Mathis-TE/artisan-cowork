"""Moteur de chiffrage : du pré-devis (produits, quantités, contexte) aux montants et à la TVA.

Les montants viennent toujours d'ici (engine.pricing et engine.tva), jamais d'un LLM.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from ... import schemas
from ...engine import pricing
from ...engine.alerts import accord_en_vigueur
from ...engine.tva import decider_tva
from ...models import Devis, DevisLigne, Regle
from ...socle.erreurs import DonneeInvalide, Introuvable
from ..referentiel.depots import DepotAccords, DepotProduits, DepotRegles

TVA_REDUITE = Decimal("5.5")


def dec(x) -> Decimal:
    return Decimal(str(x))


class MoteurChiffrage:
    def __init__(self, db: Session):
        self.produits = DepotProduits(db)
        self.regles = DepotRegles(db)
        self.accords = DepotAccords(db)

    def chiffrer(self, entree: schemas.PreDevisIn, jour: date) -> schemas.PreDevisOut:
        """Chiffre chaque ligne (prix, pose majorée, TVA décidée par les règles) puis les totaux. Rien n'est enregistré."""
        regles = self.regles.par_code()
        majorations_connues = {c for c in regles if c.startswith("MAJ-")}
        accords = self.accords.tous()
        lignes_calc, lignes_out, alertes, mentions = [], [], [], []

        for l in entree.lignes:
            p = self.produits.trouver(l.ref_produit)
            if not p:
                raise Introuvable(f"Produit inconnu : {l.ref_produit}")
            codes = sorted(set(l.majorations) | set(entree.majorations_chantier))
            inconnus = [c for c in codes if c not in majorations_connues]
            if inconnus:
                raise DonneeInvalide(f"Majoration inconnue : {', '.join(inconnus)}")
            decision = decider_tva(p.categorie, dec(p.uw) if p.uw is not None else None, regles,
                                   entree.logement_plus_2ans, entree.local_pro)
            catalogue = pricing.ProduitCalc(p.ref, dec(p.prix_achat_ht), dec(p.coef_marge), dec(p.temps_pose_h),
                                            dec(p.taux_horaire_pose))
            pu_catalogue = pricing.arrondi(catalogue.prix_achat_ht * catalogue.coef_marge)
            produit = catalogue
            if l.pu_vente_ht is not None or l.temps_pose_h is not None:
                # Prix ou temps saisi par Bruno : le moteur part de ce prix de vente (coef 1) ; le calcul reste le sien.
                produit = pricing.ProduitCalc(
                    p.ref, dec(l.pu_vente_ht) if l.pu_vente_ht is not None else pu_catalogue,
                    Decimal(1), dec(l.temps_pose_h) if l.temps_pose_h is not None else catalogue.temps_pose_h,
                    catalogue.taux_horaire_pose)
            calc = pricing.calculer_ligne(
                produit, l.quantite, {c: dec(regles[c].majoration_pose_pct) for c in codes}, decision.taux,
                decision.code_regle,
            )
            lignes_calc.append(calc)
            lignes_out.append(schemas.LigneOut(
                ref_produit=p.ref, designation=p.designation, quantite=l.quantite, pu_vente_ht=calc.pu_vente_ht,
                total_fourniture_ht=calc.total_fourniture_ht, heures_pose=calc.heures_totales,
                total_pose_ht=calc.total_pose_ht, taux_tva=calc.taux_tva, code_regle_tva=calc.code_regle_tva,
                explication_tva=decision.explication, majorations=codes, source_catalogue=p.source,
                pu_catalogue_ht=pu_catalogue, temps_pose_unitaire_h=produit.temps_pose_h,
                temps_pose_catalogue_h=catalogue.temps_pose_h,
            ))
            mention = regles[decision.code_regle].mention_obligatoire
            if decision.taux == TVA_REDUITE and mention not in mentions:
                mentions.append(mention)
            if not p.fournisseur.interne and not any(
                    accord_en_vigueur(a, jour) for a in accords if a.fournisseur_id == p.fournisseur_id):
                msg = f"{p.fournisseur.nom} : pas d'accord en vigueur, remise négociée non applicable ({p.ref})"
                if msg not in alertes:
                    alertes.append(msg)

        t = pricing.totaux(lignes_calc)
        return schemas.PreDevisOut(
            lignes=lignes_out, fourniture_ht=t["fourniture_ht"], pose_ht=t["pose_ht"], heures=t["heures"],
            total_ht=t["total_ht"], tva=[schemas.TvaVentilee(**x) for x in t["tva"]], total_ttc=t["total_ttc"],
            mentions_obligatoires=mentions, alertes=alertes,
        )

    def appliquer(self, d: Devis, entree: schemas.DevisCreate, jour: date) -> None:
        """Chiffre le pré-devis et recopie client, contexte, lignes et totaux dans le devis."""
        calc = self.chiffrer(entree.pre_devis, jour)
        d.client, d.ville, d.objet = entree.client, entree.ville, entree.objet
        d.logement_plus_2ans, d.local_pro = entree.pre_devis.logement_plus_2ans, entree.pre_devis.local_pro
        d.total_ht, d.total_ttc = calc.total_ht, calc.total_ttc
        if not any(t.taux == TVA_REDUITE for t in calc.tva):
            d.attestation_tva = "non_applicable"
        elif d.attestation_tva in (None, "non_applicable"):
            d.attestation_tva = "a_fournir"
        d.lignes = [DevisLigne(
            produit_ref=l.ref_produit, quantite=l.quantite, pu_vente_ht=l.pu_vente_ht,
            total_fourniture_ht=l.total_fourniture_ht, heures_pose=l.heures_pose, total_pose_ht=l.total_pose_ht,
            taux_tva=float(l.taux_tva), code_regle_tva=l.code_regle_tva, majorations=",".join(l.majorations),
        ) for l in calc.lignes]

    def detailler(self, d: Devis) -> schemas.DevisDetailOut:
        """Devis enregistré -> document client : lignes, majoration de pose isolée, ventilation TVA, mentions.
        Relit les montants stockés (pas de rechiffrage : le prix du catalogue a pu changer depuis)."""
        regles = self.regles.par_code()
        lignes_calc, lignes_out, mentions = [], [], []
        for l in sorted(d.lignes, key=lambda x: x.id):
            ligne_out, ligne_calc = self._detailler_ligne(l, regles)
            lignes_out.append(ligne_out)
            lignes_calc.append(ligne_calc)
            regle = regles.get(l.code_regle_tva)
            if regle and ligne_calc.taux_tva == TVA_REDUITE and regle.mention_obligatoire not in mentions:
                mentions.append(regle.mention_obligatoire)
        t = pricing.totaux(lignes_calc)
        return schemas.DevisDetailOut(
            **schemas.DevisOut.model_validate(d).model_dump(), lignes=lignes_out, fourniture_ht=t["fourniture_ht"],
            pose_ht=t["pose_ht"], heures=t["heures"], tva=[schemas.TvaVentilee(**x) for x in t["tva"]],
            mentions_obligatoires=mentions,
        )

    @staticmethod
    def _detailler_ligne(l: DevisLigne, regles: dict[str, Regle]) -> tuple[schemas.LigneDevisOut, pricing.LigneCalculee]:
        p = l.produit
        taux_h = dec(p.taux_horaire_pose)
        heures_base = dec(p.temps_pose_h) * l.quantite
        heures = dec(l.heures_pose)
        total_pose = pricing.arrondi(dec(l.total_pose_ht))
        codes = [c for c in l.majorations.split(",") if c]
        majoration = None
        if codes and heures > heures_base:
            pose_base = pricing.arrondi(heures_base * taux_h)
            majoration = schemas.MajorationLigneOut(
                codes=codes,
                libelle=" · ".join(regles[c].condition if c in regles else c for c in codes),
                pct=sum((dec(regles[c].majoration_pose_pct) for c in codes if c in regles), Decimal(0)),
                heures=heures - heures_base,
                montant_ht=total_pose - pose_base,  # la somme des deux lignes retombe sur le total stocké
            )
        else:
            pose_base, heures_base = total_pose, heures
        taux_tva = dec(l.taux_tva)
        ligne_out = schemas.LigneDevisOut(
            ref_produit=p.ref, designation=p.designation, categorie=p.categorie, dimensions=p.dimensions,
            uw=p.uw, quantite=l.quantite, pu_vente_ht=l.pu_vente_ht, total_fourniture_ht=l.total_fourniture_ht,
            taux_horaire_pose=taux_h, heures_base=heures_base, montant_pose_base_ht=pose_base,
            majorations=codes, majoration=majoration, heures_pose=heures, total_pose_ht=total_pose,
            taux_tva=taux_tva, code_regle_tva=l.code_regle_tva,
        )
        ligne_calc = pricing.LigneCalculee(
            ref=p.ref, quantite=l.quantite, pu_vente_ht=dec(l.pu_vente_ht),
            total_fourniture_ht=pricing.arrondi(dec(l.total_fourniture_ht)), heures_base=heures_base,
            heures_totales=heures, total_pose_ht=total_pose, taux_tva=taux_tva, code_regle_tva=l.code_regle_tva,
        )
        return ligne_out, ligne_calc
