"""Contrat de l'API : formats d'entrée et de sortie de chaque route (Pydantic).

Convention de nommage : `XxxIn` pour ce que le front envoie, `XxxOut` pour ce que l'API renvoie. Ces classes ont
leur miroir TypeScript dans `frontend/src/api/` : une modification ici se reporte là-bas. Les montants sont en
`Decimal` pour éviter les erreurs d'arrondi des flottants.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .graph.ontologie import FAMILLE_PAR_CATEGORIE

StatutDevis = Literal["brouillon", "envoye", "en_attente", "relance", "signe", "refuse"]
Attestation = Literal["a_fournir", "fournie", "non_fournie", "non_applicable"]


class ProduitOut(BaseModel):
    """Produit du référentiel tel qu'affiché dans le catalogue."""
    model_config = ConfigDict(from_attributes=True)
    ref: str
    categorie: str
    fournisseur: str
    designation: str
    dimensions: str
    prix_achat_ht: Decimal
    coef_marge: Decimal
    temps_pose_h: Decimal
    taux_horaire_pose: Decimal
    uw: Decimal | None
    source: str


class AccordOut(BaseModel):
    """Accord fournisseur et nombre de produits concernés."""
    id: int
    fournisseur: str
    actif: bool  # vrai seulement si l'accord est actif ET non expiré à la date du jour
    remise_pct: float
    date_fin: date | None
    produits: int
    note: str | None = None
    accord_actif: bool = True  # tel que saisi (actif peut être faux si la date est dépassée)


class RegleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    categorie: str
    condition: str
    seuil_technique: str
    taux_tva: float
    majoration_pose_pct: float
    mention_obligatoire: str
    source_reglementaire: str


class AlerteOut(BaseModel):
    """Une alerte de la page Alertes & brief. `source` dit d'où elle vient (fichier, règle, facture…)."""
    id: str
    severite: Literal["critique", "moderee", "info"]
    module: str
    titre: str
    detail: str
    source: str


class LigneIn(BaseModel):
    """Une ligne de pré-devis à chiffrer. Les champs facultatifs permettent à Bruno de corriger le prix, le temps de
    pose ou la marge proposés par le catalogue.
    """
    ref_produit: str
    quantite: int = Field(gt=0, le=1000)
    majorations: list[str] = []  # codes MAJ-CHNT-xxx
    # Saisis par Bruno à la revue : remplacent le prix (achat x coef) et le temps de pose unitaire du catalogue.
    pu_vente_ht: Decimal | None = Field(default=None, gt=0, le=1_000_000)
    temps_pose_h: Decimal | None = Field(default=None, ge=0, le=1000)
    # Contexte propre à la ligne (sinon celui du pré-devis) et coefficient de marge saisi à la main.
    logement_plus_2ans: bool | None = None
    local_pro: bool | None = None
    coef_marge_manuel: Decimal | None = Field(default=None, gt=Decimal("1"), le=Decimal("5"))


class PreDevisIn(BaseModel):
    """Demande de chiffrage : les lignes et le contexte du chantier qui décide de la TVA et des majorations."""
    lignes: list[LigneIn] = Field(min_length=1)
    majorations_chantier: list[str] = []  # appliquées à toutes les lignes de pose
    logement_plus_2ans: bool = True
    local_pro: bool = False
    budget_cible_ttc: Decimal | None = Field(default=None, gt=0)
    hors_catalogue: list[str] = []


class LigneOut(BaseModel):
    """Ligne chiffrée par le moteur, avec le détail qui justifie chaque montant (règle TVA, majorations, marge
    réelle).
    """
    ref_produit: str
    designation: str
    quantite: int
    pu_vente_ht: Decimal
    total_fourniture_ht: Decimal
    heures_pose: Decimal
    total_pose_ht: Decimal
    taux_tva: Decimal
    code_regle_tva: str
    explication_tva: str
    majorations: list[str]
    source_catalogue: str
    pu_catalogue_ht: Decimal | None = None  # prix du catalogue, pour comparer avec un prix saisi par Bruno
    temps_pose_unitaire_h: Decimal | None = None  # par unité, avant majorations
    temps_pose_catalogue_h: Decimal | None = None
    prix_achat_net_ht: Decimal = Decimal("0")
    coef_marge_applique: Decimal = Decimal("1")
    pu_vente_bruno_ht: Decimal = Decimal("0")
    taux_marge_reelle_pct: Decimal = Decimal("0")
    reserves_tva: list[str] = []


class TvaVentilee(BaseModel):
    """Montant de TVA pour un taux donné : un devis peut mélanger 5,5 %, 10 % et 20 %."""
    taux: Decimal
    base: Decimal
    montant: Decimal


class PreDevisOut(BaseModel):
    """Résultat du chiffrage. `alertes_bloquantes` empêche la validation (par exemple une TVA réduite sans contexte
    confirmé).
    """
    lignes: list[LigneOut]
    fourniture_ht: Decimal
    pose_ht: Decimal
    heures: Decimal
    total_ht: Decimal
    tva: list[TvaVentilee]
    total_ttc: Decimal
    mentions_obligatoires: list[str]
    alertes: list[str]
    alertes_bloquantes: list[str] = []
    suggestions_equivalents: list[str] = []


class DevisCreate(BaseModel):
    """Création d'un devis à partir d'un pré-devis chiffré."""
    client: str
    ville: str = ""
    objet: str = ""
    pre_devis: PreDevisIn


class DevisOut(BaseModel):
    """Devis résumé, pour les listes."""
    model_config = ConfigDict(from_attributes=True)
    numero: str
    date_emission: date
    client: str
    ville: str
    objet: str
    statut: StatutDevis
    nb_relances: int
    attestation_tva: Attestation
    total_ht: Decimal
    total_ttc: Decimal
    valide_par_bruno: bool
    logement_plus_2ans: bool
    local_pro: bool
    origine: str = "application"
    remarque: str = ""


class AttestationIn(BaseModel):
    attestation_tva: Attestation


class MajorationLigneOut(BaseModel):
    codes: list[str]
    libelle: str
    pct: Decimal
    heures: Decimal
    montant_ht: Decimal


class LigneDevisOut(BaseModel):
    ref_produit: str
    designation: str
    categorie: str
    dimensions: str
    uw: Decimal | None
    quantite: int
    pu_vente_ht: Decimal
    total_fourniture_ht: Decimal
    taux_horaire_pose: Decimal
    heures_base: Decimal  # temps catalogue x quantité, hors majorations
    montant_pose_base_ht: Decimal
    majorations: list[str]  # codes appliqués à la ligne : de quoi rouvrir le devis dans l'éditeur
    majoration: MajorationLigneOut | None  # surcoût de pose lié aux majorations (accès, dépose…)
    heures_pose: Decimal
    total_pose_ht: Decimal
    taux_tva: Decimal
    code_regle_tva: str


class DevisDetailOut(DevisOut):
    """Devis enregistré avec ses lignes : de quoi éditer le document client."""
    lignes: list[LigneDevisOut]
    fourniture_ht: Decimal
    pose_ht: Decimal
    heures: Decimal
    tva: list[TvaVentilee]
    mentions_obligatoires: list[str]


class StatutIn(BaseModel):
    statut: StatutDevis


# ---------- Suivi commercial : affaires, clients, notes ----------
Phase = Literal["contact", "visite", "devis_a_faire", "devis_envoye", "signe", "perdu"]
Origine = Literal["saisie", "fichier", "photo", "vocal"]


class ContexteIn(BaseModel):
    """Contexte du chantier. Un champ absent n'est pas modifié ; null le remet à « inconnu »."""
    logement_plus_2ans: bool | None = None
    local_pro: bool | None = None
    etage: int | None = Field(default=None, ge=0, le=60)
    sans_ascenseur: bool | None = None
    acces_difficile: bool | None = None
    zone_abf: bool | None = None
    depose_integrale: bool | None = None
    annee_construction: int | None = Field(default=None, ge=1000, le=2100)


class AffaireIn(BaseModel):
    client_nom: str = Field(min_length=1, max_length=200)
    type_client: Literal["particulier", "sci", "collectivite", "pro"] = "particulier"
    titre: str = Field(min_length=1, max_length=200)
    adresse: str = ""
    ville: str = ""
    budget_ht: float | None = Field(default=None, ge=0)
    echeance: str = ""


class PhaseIn(BaseModel):
    phase: Phase


class NoteIn(BaseModel):
    texte: str = Field(min_length=1, max_length=10000)
    origine: Origine = "saisie"
    fichier: str | None = None


class NoteTexteIn(BaseModel):
    texte: str = Field(min_length=1, max_length=10000)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    affaire_id: int
    origine: Origine
    texte: str
    fichier: str | None
    cree_le: datetime


class AffaireOut(BaseModel):
    id: int
    client_id: int
    client_nom: str
    titre: str
    adresse: str
    ville: str
    phase: Phase
    budget_ht: float | None
    echeance: str
    nb_notes: int
    devis_numero: str | None
    devis_statut: StatutDevis | None
    devis_total_ht: Decimal | None = None  # total du dernier devis : le prix réel une fois signé
    logement_plus_2ans: bool | None
    local_pro: bool | None
    etage: int | None
    sans_ascenseur: bool | None
    acces_difficile: bool | None
    zone_abf: bool | None
    depose_integrale: bool | None
    annee_construction: int | None


class AffaireDetailOut(AffaireOut):
    notes: list[NoteOut]
    devis: list[DevisOut]


class ClientDetailOut(BaseModel):
    id: int
    nom: str
    type_client: str
    telephone: str
    email: str
    affaires: list[AffaireOut]


# ---------- Devis assisté ----------
class QuestionContexte(BaseModel):
    champ: Literal["logement_plus_2ans", "local_pro"]
    question: str


class BrouillonIn(BaseModel):
    """Demande de devis assisté à partir des notes d'une affaire."""
    notes_ids: list[int] | None = None  # absent : toutes les notes de l'affaire ; [] : aucune
    complement: str = Field(default="", max_length=4000)
    reponses: ContexteIn | None = None
    extraction: dict | None = None  # extraction précédente : recalcul sans rappeler le modèle


class BrouillonOut(BaseModel):
    """Devis assisté proposé à Bruno : lignes extraites des notes, chiffrage, questions qui bloquent la TVA et
    points à vérifier.
    """
    extraction: dict  # Extraction (lignes justifiées, faits, méthode llm/secours)
    contexte: dict[str, bool | int | None]
    justifications: dict[str, str]
    questions_contexte: list[QuestionContexte]  # bloquent la TVA et la validation
    points_a_verifier: list[str]  # ne bloquent pas : produit non reconnu, précision à demander…
    a_chiffrer_plus_tard: list[str]
    pre_devis_in: PreDevisIn | None
    chiffrage: PreDevisOut | None
    tva_bloquee: bool
    alertes: list[str]
    sources: list[str]


class DevisAffaireIn(BaseModel):
    """Validation d'un devis assisté par Bruno, avec le contexte qu'il a confirmé."""
    pre_devis: PreDevisIn
    notes_ids: list[int] | None = None  # absent : toutes les notes de l'affaire ; [] : aucune
    objet: str = ""
    contexte: ContexteIn  # contexte vu et confirmé par Bruno sur l'écran de revue


class TexteProposeOut(BaseModel):
    """Texte lu sur une photo ou un vocal, proposé à Bruno avant d'être enregistré comme note."""
    texte: str
    fichier: str  # nom de l'original conservé dans les envois


# ---------- Référentiel modifiable par Bruno ----------
class ProduitMaj(BaseModel):
    """Modification d'un produit du référentiel par Bruno."""
    fournisseur: str
    categorie: str
    designation: str = Field(min_length=1)
    dimensions: str = ""
    prix_achat_ht: Decimal = Field(gt=0)
    coef_marge: Decimal = Field(gt=0)
    temps_pose_h: Decimal = Field(ge=0)
    taux_horaire_pose: Decimal = Field(ge=0)
    uw: Decimal | None = Field(default=None, gt=0)
    source: str = ""

    @field_validator("categorie")
    @classmethod
    def categorie_connue(cls, v: str) -> str:
        if v not in FAMILLE_PAR_CATEGORIE:
            raise ValueError(f"Catégorie inconnue : {v}. Choix : {', '.join(FAMILLE_PAR_CATEGORIE)}")
        return v


class ProduitIn(ProduitMaj):
    """Création d'un produit du référentiel."""
    ref: str

    @field_validator("ref")
    @classmethod
    def ref_propre(cls, v: str) -> str:
        v = v.strip().upper()
        if not v:
            raise ValueError("Référence obligatoire.")
        return v


class ChoixReferentielOut(BaseModel):
    categories: list[str]
    fournisseurs: list[str]


class AccordIn(BaseModel):
    """Modification d'un accord fournisseur."""
    accord_actif: bool
    remise_pct: float = Field(ge=0, le=100)
    date_fin: date | None = None
    note: str | None = ""


class AccordModifieOut(BaseModel):
    id: int
    fournisseur: str
    accord_actif: bool
    remise_pct: float
    date_fin: date | None
    note: str | None


# ---------- Planning des poses ----------
class PoseIn(BaseModel):
    """Création ou modification d'une pose du planning."""
    semaine: str = ""  # vide : pose à planifier
    jour: str = ""
    equipe: str = ""
    client_nom: str = ""
    adresse: str = ""
    ouvrage: str = Field(min_length=1)
    heures_prevues: float = Field(ge=0)
    heures_reelles: float | None = Field(default=None, ge=0)  # vide : pose pas encore faite
    note_incident: str = ""
    affaire_id: int | None = None


# ---------- Copilote ----------
class MessageIn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class QuestionIn(BaseModel):
    """Question au copilote, avec l'historique de la conversation."""
    question: str = Field(min_length=1, max_length=1000)
    historique: list[MessageIn] = Field(default=[], max_length=20)


class AppelOutilOut(BaseModel):
    """Un outil du graphe appelé par le copilote (gardé pour le débogage, plus affiché à Bruno)."""
    nom: str
    arguments: dict
    resultat: dict | None
    erreur: str | None


class ReponseOut(BaseModel):
    """Réponse du copilote : texte, sources citées et alertes des garde-fous."""
    reponse: str
    sources: list[str]
    outils: list[AppelOutilOut]
    modele: str
    jetons: int
    alertes: list[str]


# ---------- Connexion ----------
class ConnexionIn(BaseModel):
    utilisateur: str = Field(max_length=100)
    mot_de_passe: str = Field(max_length=200)


class SessionOut(BaseModel):
    """État de la session renvoyé au front après connexion ou au chargement."""
    connecte: bool
    utilisateur: str | None
    protection: bool  # faux : aucun mot de passe configuré, l'application est ouverte (local)
