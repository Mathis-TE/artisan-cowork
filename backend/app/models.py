"""Modèle relationnel (inspiré de docs/modelisation_et_architecture.md, version MVP)."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Fournisseur(Base):
    """Un fournisseur du catalogue. `interne` marque les produits fabriqués par l'atelier : ils n'ont jamais
    d'accord de remise.
    """
    __tablename__ = "fournisseurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String, unique=True)
    interne: Mapped[bool] = mapped_column(Boolean, default=False)  # fabrication Atelier Michel : pas d'accord
    accords: Mapped[list["Accord"]] = relationship(back_populates="fournisseur")
    produits: Mapped[list["Produit"]] = relationship(back_populates="fournisseur")


class Accord(Base):
    """Accord de partenariat avec un fournisseur : remise négociée et date de fin. Un accord échu n'est plus
    appliqué, et les alertes préviennent Bruno avant l'échéance.
    """
    __tablename__ = "accords_fournisseurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    fournisseur_id: Mapped[int] = mapped_column(ForeignKey("fournisseurs.id"))
    accord_actif: Mapped[bool] = mapped_column(Boolean)
    remise_pct: Mapped[float] = mapped_column(Float, default=0)
    date_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    fournisseur: Mapped[Fournisseur] = relationship(back_populates="accords")


class Produit(Base):
    """Produit du référentiel, avec tout ce qu'il faut pour le chiffrer : prix d'achat, coefficient de marge, temps
    et taux horaire de pose, coefficient Uw (performance thermique, utile aux règles RGE). Recopié dans le graphe
    Neo4j pour le copilote.
    """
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
    """Règle RGE, TVA ou majoration de pose du référentiel (`RGE-FEN-01`, `MAJ-CHNT-ACCES-08`…). Le moteur
    l'applique, et le devis cite son code et sa source réglementaire.
    """
    __tablename__ = "regles"
    code: Mapped[str] = mapped_column(String, primary_key=True)  # ex. RGE-FEN-01, MAJ-CHNT-ACCES-08
    categorie: Mapped[str] = mapped_column(String)
    condition: Mapped[str] = mapped_column(String)
    seuil_technique: Mapped[str] = mapped_column(String)
    taux_tva: Mapped[float] = mapped_column(Float)
    majoration_pose_pct: Mapped[float] = mapped_column(Float, default=0)
    mention_obligatoire: Mapped[str] = mapped_column(String)
    source_reglementaire: Mapped[str] = mapped_column(String)


class Devis(Base):
    """Un devis. Les totaux sont figés à la création par le moteur de calcul. `valide_par_bruno` garantit qu'aucun
    devis ne part sans validation humaine. Les devis importés du tableur (`origine = suivi_excel`) n'ont pas de
    lignes.
    """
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
    # devis assisté : affaire d'origine et notes utilisées (liste JSON d'identifiants)
    affaire_id: Mapped[int | None] = mapped_column(ForeignKey("affaires.id"), nullable=True)
    notes_ids: Mapped[str] = mapped_column(String, default="[]")
    # « application » (créé ici) ou « suivi_excel » (historique importé du tableur, sans lignes)
    origine: Mapped[str] = mapped_column(String, default="application")
    remarque: Mapped[str] = mapped_column(String, default="")
    affaire: Mapped["Affaire | None"] = relationship(back_populates="devis")
    lignes: Mapped[list["DevisLigne"]] = relationship(back_populates="devis", cascade="all, delete-orphan")


class DevisLigne(Base):
    """Une ligne de devis : produit, quantité, fourniture, pose et TVA, avec le code de la règle appliquée pour la
    traçabilité.
    """
    __tablename__ = "devis_lignes"
    id: Mapped[int] = mapped_column(primary_key=True)
    devis_id: Mapped[int] = mapped_column(ForeignKey("devis.id"))
    produit_ref: Mapped[str] = mapped_column(ForeignKey("produits_referentiel.ref"))
    quantite: Mapped[int] = mapped_column(Integer)
    pu_vente_ht: Mapped[float] = mapped_column(Numeric(10, 2))
    total_fourniture_ht: Mapped[float] = mapped_column(Numeric(12, 2))
    heures_pose: Mapped[float] = mapped_column(Numeric(8, 2))
    total_pose_ht: Mapped[float] = mapped_column(Numeric(12, 2))
    taux_tva: Mapped[float] = mapped_column(Float)
    code_regle_tva: Mapped[str] = mapped_column(String)
    majorations: Mapped[str] = mapped_column(String, default="")  # codes séparés par des virgules
    devis: Mapped[Devis] = relationship(back_populates="lignes")
    produit: Mapped[Produit] = relationship()


# ---------- Suivi commercial : clients, affaires, notes ----------
PHASES = ("contact", "visite", "devis_a_faire", "devis_envoye", "signe", "perdu")
ORIGINES = ("saisie", "fichier", "photo", "vocal")
# Contexte du chantier : None signifie « inconnu », jamais « non ».
CHAMPS_CONTEXTE = (
    "logement_plus_2ans", "local_pro", "etage", "sans_ascenseur", "acces_difficile", "zone_abf",
    "depose_integrale", "annee_construction",
)


class Client(Base):
    """Un client de l'atelier (particulier, SCI, collectivité ou professionnel) et ses affaires."""
    __tablename__ = "clients"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String, unique=True)
    type_client: Mapped[str] = mapped_column(String, default="particulier")  # particulier / sci / collectivite / pro
    telephone: Mapped[str] = mapped_column(String, default="")
    email: Mapped[str] = mapped_column(String, default="")
    affaires: Mapped[list["Affaire"]] = relationship(back_populates="client", cascade="all, delete-orphan")


class Affaire(Base):
    """Une affaire du pipeline commercial, du premier contact à la signature (champ `phase`, valeurs dans PHASES).

    Les champs de contexte du chantier (ancienneté du logement, étage, accès, zone ABF…) décident de la TVA et
    des majorations. `None` veut dire « inconnu » : le devis assisté pose alors la question à Bruno au lieu de
    supposer.
    """
    __tablename__ = "affaires"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    titre: Mapped[str] = mapped_column(String)
    adresse: Mapped[str] = mapped_column(String, default="")
    ville: Mapped[str] = mapped_column(String, default="")
    phase: Mapped[str] = mapped_column(String, default="contact")
    budget_ht: Mapped[float | None] = mapped_column(Float, nullable=True)
    echeance: Mapped[str] = mapped_column(String, default="")
    annee_construction: Mapped[int | None] = mapped_column(Integer, nullable=True)
    logement_plus_2ans: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    local_pro: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    etage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sans_ascenseur: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    acces_difficile: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    zone_abf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    depose_integrale: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    client: Mapped[Client] = relationship(back_populates="affaires")
    notes: Mapped[list["Note"]] = relationship(back_populates="affaire", cascade="all, delete-orphan",
                                               order_by="Note.cree_le")
    devis: Mapped[list[Devis]] = relationship(back_populates="affaire")


class Note(Base):
    """Note de chantier rattachée à une affaire : saisie, fichier texte, photo (OCR) ou vocal (transcription).
    `fichier` garde le nom de l'original conservé.
    """
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    affaire_id: Mapped[int] = mapped_column(ForeignKey("affaires.id"))
    origine: Mapped[str] = mapped_column(String, default="saisie")
    texte: Mapped[str] = mapped_column(Text)
    fichier: Mapped[str | None] = mapped_column(String, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    affaire: Mapped[Affaire] = relationship(back_populates="notes")


# ---------- Modules métier (repris de la branche de Daryl) : factures, comptabilité, planning ----------
class FactureFournisseur(Base):
    """Facture fournisseur scannée puis lue par OCR et LLM. `calcul_juste` dit si les totaux sont cohérents ;
    `ecart_accord_pct` mesure l'écart au prix négocié dans l'accord.
    """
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
    lignes: Mapped[list["FactureLigne"]] = relationship(back_populates="facture", cascade="all, delete-orphan")


class FactureLigne(Base):
    """Ligne d'une facture fournisseur, reliée si possible à un produit du catalogue (`produit_ref_canonique`)."""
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


class MouvementComptable(Base):
    """Écriture comptable : export du cabinet (CSV) ou facture scannée passée au journal des achats. Journaux : VE
    ventes, BQ banque, AC achats, OD opérations diverses.
    """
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
    source_import: Mapped[str] = mapped_column(String, default="export_csv")


class PlanningPose(Base):
    """Une pose prévue ou réalisée. Créée « à planifier » à la signature d'une affaire, puis planifiée par Bruno ;
    l'écart entre heures prévues et réelles alimente les alertes.
    """
    __tablename__ = "planning_poses"
    id: Mapped[int] = mapped_column(primary_key=True)
    affaire_id: Mapped[int | None] = mapped_column(ForeignKey("affaires.id"), nullable=True)
    semaine: Mapped[str] = mapped_column(String, default="")
    jour: Mapped[str] = mapped_column(String, default="")
    equipe: Mapped[str] = mapped_column(String, default="")
    client_nom: Mapped[str] = mapped_column(String, default="")
    adresse: Mapped[str] = mapped_column(String, default="")
    ouvrage: Mapped[str] = mapped_column(String, default="")
    heures_prevues: Mapped[float] = mapped_column(Numeric(6, 2), default=0)
    heures_reelles: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    note_incident: Mapped[str] = mapped_column(String, default="")
