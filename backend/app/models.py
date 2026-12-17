"""Modèle relationnel complet des Ateliers Michel (12+ tables SQL : référentiel, CRM, notes, planning, factures, compta)."""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Fournisseur(Base):
    __tablename__ = "fournisseurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String, unique=True)
    interne: Mapped[bool] = mapped_column(Boolean, default=False)  # fabrication Atelier Michel : pas d'accord
    alias_factures: Mapped[str] = mapped_column(String, default="[]")  # JSON list string of invoice aliases
    accords: Mapped[list["Accord"]] = relationship(back_populates="fournisseur")
    produits: Mapped[list["Produit"]] = relationship(back_populates="fournisseur")
    factures: Mapped[list["FactureFournisseur"]] = relationship(back_populates="fournisseur")


class Accord(Base):
    __tablename__ = "accords_fournisseurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    fournisseur_id: Mapped[int] = mapped_column(ForeignKey("fournisseurs.id"))
    accord_actif: Mapped[bool] = mapped_column(Boolean)
    remise_pct: Mapped[float] = mapped_column(Float, default=0)
    date_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    fournisseur: Mapped[Fournisseur] = relationship(back_populates="accords")


class Produit(Base):
    __tablename__ = "produits_referentiel"
    ref: Mapped[str] = mapped_column(String, primary_key=True)
    fournisseur_id: Mapped[int] = mapped_column(ForeignKey("fournisseurs.id"))
    categorie: Mapped[str] = mapped_column(String)
    designation: Mapped[str] = mapped_column(String)
    dimensions: Mapped[str] = mapped_column(String)
    prix_achat_ht: Mapped[float] = mapped_column(Numeric(10, 2))
    coef_marge: Mapped[float] = mapped_column(Numeric(6, 3))
    temps_pose_h: Mapped[float] = mapped_column(Numeric(6, 2))
    taux_horaire_pose: Mapped[float] = mapped_column(Numeric(8, 2))
    uw: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    source: Mapped[str] = mapped_column(String)
    fournisseur: Mapped[Fournisseur] = relationship(back_populates="produits")


class Regle(Base):
    __tablename__ = "regles"
    code: Mapped[str] = mapped_column(String, primary_key=True)  # ex. RGE-FEN-01, MAJ-CHNT-ACCES-08
    categorie: Mapped[str] = mapped_column(String)
    condition: Mapped[str] = mapped_column(String)
    seuil_technique: Mapped[str] = mapped_column(String)
    taux_tva: Mapped[float] = mapped_column(Float)
    majoration_pose_pct: Mapped[float] = mapped_column(Float, default=0)
    mention_obligatoire: Mapped[str] = mapped_column(String)
    source_reglementaire: Mapped[str] = mapped_column(String)


class Client(Base):
    __tablename__ = "clients"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String, unique=True)
    type_client: Mapped[str] = mapped_column(String, default="particulier")  # particulier / sci / collectivite
    telephone: Mapped[str] = mapped_column(String, default="")
    email: Mapped[str] = mapped_column(String, default="")
    chantiers: Mapped[list["Chantier"]] = relationship(back_populates="client", cascade="all, delete-orphan")


class Chantier(Base):
    __tablename__ = "chantiers"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    adresse: Mapped[str] = mapped_column(String, default="")
    ville: Mapped[str] = mapped_column(String, default="")
    annee_construction: Mapped[int | None] = mapped_column(Integer, nullable=True)
    est_local_pro: Mapped[bool] = mapped_column(Boolean, default=False)
    etage: Mapped[int] = mapped_column(Integer, default=0)
    sans_ascenseur: Mapped[bool] = mapped_column(Boolean, default=False)
    acces_difficile: Mapped[bool] = mapped_column(Boolean, default=False)
    zone_abf: Mapped[bool] = mapped_column(Boolean, default=False)
    client: Mapped[Client] = relationship(back_populates="chantiers")
    notes: Mapped[list["NoteChantier"]] = relationship(back_populates="chantier")
    devis: Mapped[list["Devis"]] = relationship(back_populates="chantier")


class NoteChantier(Base):
    __tablename__ = "notes_chantier"
    id: Mapped[int] = mapped_column(primary_key=True)
    chantier_id: Mapped[int | None] = mapped_column(ForeignKey("chantiers.id"), nullable=True)
    fichier: Mapped[str | None] = mapped_column(String, nullable=True)
    client_nom: Mapped[str] = mapped_column(String, default="")
    source_type: Mapped[str] = mapped_column(String, default="texte")  # texte / vocal / upload
    contenu_brut: Mapped[str] = mapped_column(Text)
    entites_extraites: Mapped[str] = mapped_column(Text, default="{}")  # JSON string
    statut_note: Mapped[str] = mapped_column(String, default="a_analyser")  # a_analyser / pre_devis / valide / incomplete
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    chantier: Mapped[Optional[Chantier]] = relationship(back_populates="notes")
    devis: Mapped[list["Devis"]] = relationship(back_populates="note")


class Devis(Base):
    __tablename__ = "devis"
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String, unique=True)
    date_emission: Mapped[date] = mapped_column(Date)
    client: Mapped[str] = mapped_column(String)
    ville: Mapped[str] = mapped_column(String, default="")
    objet: Mapped[str] = mapped_column(String, default="")
    statut: Mapped[str] = mapped_column(String, default="brouillon")
    nb_relances: Mapped[int] = mapped_column(Integer, default=0)
    attestation_tva: Mapped[str] = mapped_column(String, default="non_applicable")
    total_ht: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    total_ttc: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    valide_par_bruno: Mapped[bool] = mapped_column(Boolean, default=False)
    # contexte du chantier, gardé pour rechiffrer le devis quand on le modifie
    logement_plus_2ans: Mapped[bool] = mapped_column(Boolean, default=True)
    local_pro: Mapped[bool] = mapped_column(Boolean, default=False)
    chantier_id: Mapped[int | None] = mapped_column(ForeignKey("chantiers.id"), nullable=True)
    note_id: Mapped[int | None] = mapped_column(ForeignKey("notes_chantier.id"), nullable=True)
    taux_tva_resume: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_import: Mapped[str] = mapped_column(String, default="application")
    lignes: Mapped[list["DevisLigne"]] = relationship(back_populates="devis", cascade="all, delete-orphan")
    chantier: Mapped[Optional[Chantier]] = relationship(back_populates="devis")
    note: Mapped[Optional[NoteChantier]] = relationship(back_populates="devis")
    poses: Mapped[list["PlanningPose"]] = relationship(back_populates="devis")
    mouvements: Mapped[list["MouvementComptable"]] = relationship(back_populates="devis")


class DevisLigne(Base):
    __tablename__ = "devis_lignes"
    id: Mapped[int] = mapped_column(primary_key=True)
    devis_id: Mapped[int] = mapped_column(ForeignKey("devis.id"))
    produit_ref: Mapped[str] = mapped_column(ForeignKey("produits_referentiel.ref"))
    quantite: Mapped[int] = mapped_column(Integer)
    pu_achat_ht: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    coef_marge: Mapped[float] = mapped_column(Numeric(6, 3), default=1)
    pu_vente_ht: Mapped[float] = mapped_column(Numeric(10, 2))
    total_fourniture_ht: Mapped[float] = mapped_column(Numeric(12, 2))
    heures_pose: Mapped[float] = mapped_column(Numeric(8, 2))
    majoration_mo_pct: Mapped[float] = mapped_column(Float, default=0)
    total_pose_ht: Mapped[float] = mapped_column(Numeric(12, 2))
    taux_tva: Mapped[float] = mapped_column(Float)
    code_regle_tva: Mapped[str] = mapped_column(String)
    majorations: Mapped[str] = mapped_column(String, default="")  # codes séparés par des virgules
    devis: Mapped[Devis] = relationship(back_populates="lignes")
    produit: Mapped[Produit] = relationship()


class PlanningPose(Base):
    __tablename__ = "planning_poses"
    id: Mapped[int] = mapped_column(primary_key=True)
    devis_id: Mapped[int | None] = mapped_column(ForeignKey("devis.id"), nullable=True)
    semaine: Mapped[str] = mapped_column(String, default="")
    jour: Mapped[str] = mapped_column(String, default="")
    equipe: Mapped[str] = mapped_column(String, default="")
    client_nom: Mapped[str] = mapped_column(String, default="")
    adresse: Mapped[str] = mapped_column(String, default="")
    ouvrage: Mapped[str] = mapped_column(String, default="")
    heures_prevues: Mapped[float] = mapped_column(Numeric(6, 2), default=0)
    heures_reelles: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    note_incident: Mapped[str] = mapped_column(String, default="")
    devis: Mapped[Optional[Devis]] = relationship(back_populates="poses")


class FactureFournisseur(Base):
    __tablename__ = "factures_fournisseurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    fournisseur_id: Mapped[int | None] = mapped_column(ForeignKey("fournisseurs.id"), nullable=True)
    fournisseur_nom: Mapped[str] = mapped_column(String)
    numero_facture: Mapped[str] = mapped_column(String, unique=True)
    date_facture: Mapped[date] = mapped_column(Date)
    total_ht: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    tva_20: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    total_ttc: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    statut_paiement: Mapped[str] = mapped_column(String, default="en_attente")  # payee / en_attente / avoir_attendu
    mention_manuscrite: Mapped[str] = mapped_column(String, default="")
    chemin_scan: Mapped[str] = mapped_column(String, default="")
    calcul_juste: Mapped[bool] = mapped_column(Boolean, default=True)
    ecart_accord_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    fournisseur: Mapped[Optional[Fournisseur]] = relationship(back_populates="factures")
    lignes: Mapped[list["FactureLigne"]] = relationship(back_populates="facture", cascade="all, delete-orphan")
    mouvements: Mapped[list["MouvementComptable"]] = relationship(back_populates="facture_fournisseur")


class FactureLigne(Base):
    __tablename__ = "factures_lignes"
    id: Mapped[int] = mapped_column(primary_key=True)
    facture_id: Mapped[int] = mapped_column(ForeignKey("factures_fournisseurs.id"))
    ref_fournisseur_brute: Mapped[str] = mapped_column(String, default="")
    produit_ref_canonique: Mapped[str | None] = mapped_column(ForeignKey("produits_referentiel.ref"), nullable=True)
    designation: Mapped[str] = mapped_column(String, default="")
    quantite: Mapped[int] = mapped_column(Integer, default=1)
    pu_ht_facture: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    ecart_accord_ht: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    facture: Mapped[FactureFournisseur] = relationship(back_populates="lignes")
    produit: Mapped[Optional[Produit]] = relationship()


class MouvementComptable(Base):
    __tablename__ = "mouvements_comptables"
    id: Mapped[int] = mapped_column(primary_key=True)
    sens: Mapped[str] = mapped_column(String)  # entree / sortie
    journal: Mapped[str] = mapped_column(String)  # VE / BQ / AC / OD
    date_operation: Mapped[date] = mapped_column(Date)
    libelle: Mapped[str] = mapped_column(String, default="")
    client_ou_tiers: Mapped[str] = mapped_column(String, default="")
    piece_ref: Mapped[str] = mapped_column(String, default="")
    montant_ht: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    taux_tva: Mapped[float] = mapped_column(Float, default=20.0)
    montant_tva: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    montant_ttc: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    devis_id: Mapped[int | None] = mapped_column(ForeignKey("devis.id"), nullable=True)
    facture_fournisseur_id: Mapped[int | None] = mapped_column(ForeignKey("factures_fournisseurs.id"), nullable=True)
    source_import: Mapped[str] = mapped_column(String, default="export_csv")
    devis: Mapped[Optional[Devis]] = relationship(back_populates="mouvements")
    facture_fournisseur: Mapped[Optional[FactureFournisseur]] = relationship(back_populates="mouvements")
