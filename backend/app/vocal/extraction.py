"""Lecture de la transcription par un LLM : du texte libre au pré-devis structuré.

Le LLM choisit des références du catalogue, des quantités et des majorations ; il ne calcule rien.
Sa réponse est ensuite contrôlée par du code (références et codes inconnus écartés, contexte TVA manquant
signalé), puis chiffrée par le moteur déterministe.

- DEVIS_LLM_FOURNISSEUR ollama, groq ou gemini (vide = celui du copilote, LLM_FOURNISSEUR)
- DEVIS_LLM_MODEL       modèle qui rédige le devis (vide = celui du fournisseur : LLM_MODEL, GEMINI_MODEL…)
- DEVIS_LLM_MAX_TOKENS  4000 par défaut : une visite peut compter une dizaine de lignes (et Gemini compte sa
                        réflexion dans ce plafond)
"""
import os
import re
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..copilote.llm import creer_chat


class LigneExtraite(BaseModel):
    """Une ligne du pré-devis telle que le LLM la propose."""
    ref_produit: str = Field(description="Référence exacte d'un produit du catalogue fourni")
    quantite: int = Field(ge=1, le=1000, description="Nombre d'unités ; 1 si le commercial ne le dit pas")
    entendu: str = Field(description="Passage de la transcription qui justifie cette ligne, mot pour mot")


class DevisExtrait(BaseModel):
    """Schéma imposé au LLM (sortie structurée). Les descriptions des champs lui servent de consignes."""
    client: str = Field(default="", description="Nom du client tel qu'il est dit ; vide s'il n'est pas dit")
    ville: str = Field(default="", description="Ville du chantier ; vide si elle n'est pas dite")
    objet: str = Field(default="", description="Résumé court des travaux, par exemple « Baie alu et 3 volets roulants »")
    lignes: list[LigneExtraite] = Field(default=[], description="Une ligne par produit demandé")
    majorations_chantier: list[str] = Field(
        default=[], description="Codes de majoration du catalogue, seulement si la contrainte est dite explicitement")
    logement_plus_2ans: bool | None = Field(
        default=None, description="true si le logement a plus de 2 ans, false s'il est neuf, null si rien n'est dit")
    local_pro: bool | None = Field(
        default=None, description="true pour un local professionnel (bureau, commerce), null si rien n'est dit")
    zones_ombre: list[str] = Field(
        default=[], description="Informations manquantes, incertaines ou reportées, à faire confirmer par Bruno")


CONSIGNES = """Tu es l'assistant des Ateliers Michel, menuiserie. Tu reçois la transcription automatique d'un mémo
vocal enregistré par un commercial pendant ou après une visite de chantier. Tu remplis le pré-devis correspondant.

Règles :
1. N'utilise que les références du catalogue ci-dessous. Choisis celle dont la catégorie, le matériau et le type
   correspondent le mieux à ce qui est dit. S'il y a plusieurs candidates, prends la plus proche et dis-le dans
   zones_ombre. Un produit d'un autre type ou d'un autre matériau n'est jamais un substitut : un volet battant
   n'est pas un volet roulant, une fenêtre bois n'est pas une fenêtre PVC. Si le catalogue n'a pas le produit
   demandé, ne crée pas de ligne : écris dans zones_ombre « Produit absent du catalogue : … ».
2. Quantité : celle qui est dite. Si elle ne l'est pas, mets 1 et signale-le dans zones_ombre.
3. Ne calcule aucun prix, aucune TVA, aucun total : le logiciel s'en charge.
4. Majorations : un code seulement si la transcription décrit la contrainte (dépose de l'ancien dormant,
   étage sans ascenseur ou accès difficile, hyper-centre ou zone ABF).
5. Ce que le client reporte (« on verra plus tard ») n'entre pas dans les lignes : signale-le dans zones_ombre.
6. Ignore les hésitations (« euh », « donc »). La transcription peut contenir des erreurs de reconnaissance :
   interprète-les avec le vocabulaire de la menuiserie et signale celles qui restent douteuses.
7. Client : le nom de famille cité, souvent au début du mémo (« Rouxel », « visite Gaudin »), tel quel.
8. Les zones_ombre sont des phrases courtes en français, une par point à vérifier."""

# Mots qui trahissent une incohérence entre ce qui a été dit et le produit retenu par le LLM.
MATERIAUX = {"alu": ("alu", "aluminium"), "PVC": ("pvc",), "bois": ("bois", "chêne", "chene", "mélèze", "meleze")}
TYPES_VOLET = ("battant", "roulant")


def _materiaux(texte: str) -> set[str]:
    """Matériaux cités dans un texte (alu, PVC, bois)."""
    t = texte.lower()
    return {m for m, mots in MATERIAUX.items() if any(re.search(rf"\b{mot}", t) for mot in mots)}


def incoherence(entendu: str, produit: "ProduitCatalogue") -> str | None:
    """Matériau ou type de volet contradictoire entre la phrase entendue et la fiche du catalogue."""
    fiche = f"{produit.ref} {produit.designation} {produit.categorie}"
    dit, retenu = _materiaux(entendu), _materiaux(fiche)
    if dit and retenu and not dit & retenu:
        return f"matériau dit : {', '.join(sorted(dit))} ; produit : {', '.join(sorted(retenu))}"
    for type_dit in TYPES_VOLET:
        autre = next(x for x in TYPES_VOLET if x != type_dit)
        if type_dit in entendu.lower() and autre in fiche.lower() and type_dit not in fiche.lower():
            return f"volet {type_dit} demandé, volet {autre} retenu"
    return None


@dataclass
class ProduitCatalogue:
    """Ce que le LLM voit d'un produit du catalogue."""
    ref: str
    designation: str
    categorie: str
    dimensions: str


@dataclass
class DevisVocal:
    """Résultat contrôlé, prêt à être chiffré par le moteur."""
    client: str
    ville: str
    objet: str
    lignes: list[LigneExtraite]
    majorations_chantier: list[str]
    logement_plus_2ans: bool
    local_pro: bool
    zones_ombre: list[str] = field(default_factory=list)


def creer_chat_devis() -> BaseChatModel:
    """Modèle de chat du devis vocal, configurable à part de celui du copilote (variables DEVIS_LLM_*)."""
    return creer_chat(modele=os.getenv("DEVIS_LLM_MODEL") or None,
                      max_tokens=int(os.getenv("DEVIS_LLM_MAX_TOKENS", "4000")),
                      nom_fournisseur=os.getenv("DEVIS_LLM_FOURNISSEUR") or None)


def prompt_systeme(catalogue: list[ProduitCatalogue], majorations: dict[str, str]) -> str:
    """Consignes, catalogue et majorations possibles, envoyés au LLM avant la transcription."""
    produits = "\n".join(f"- {p.ref} : {p.designation} ({p.categorie}, {p.dimensions} cm)" for p in catalogue)
    maj = "\n".join(f"- {code} : {condition}" for code, condition in majorations.items())
    return f"{CONSIGNES}\n\nCatalogue :\n{produits}\n\nMajorations de pose :\n{maj}"


def extraire(transcription: str, chat: BaseChatModel, catalogue: list[ProduitCatalogue],
             majorations: dict[str, str]) -> DevisExtrait:
    """Appel au LLM, sortie structurée selon DevisExtrait."""
    structure = chat.with_structured_output(DevisExtrait)
    r = structure.invoke([SystemMessage(prompt_systeme(catalogue, majorations)),
                          HumanMessage(f"Transcription du mémo vocal :\n\"\"\"\n{transcription}\n\"\"\"")])
    if r is None:
        raise ValueError("Le LLM n'a pas renvoyé de pré-devis exploitable.")
    return r if isinstance(r, DevisExtrait) else DevisExtrait.model_validate(r)


def controler(extrait: DevisExtrait, catalogue: list[ProduitCatalogue], majorations: dict[str, str]) -> DevisVocal:
    """Garde-fou déterministe : rien de ce qui sort du LLM n'atteint le moteur sans être reconnu."""
    par_ref = {p.ref: p for p in catalogue}
    zones = [z.strip() for z in extrait.zones_ombre if z.strip()]
    lignes = []
    for l in extrait.lignes:
        if l.ref_produit in par_ref:
            lignes.append(l)
            if ecart := incoherence(l.entendu, par_ref[l.ref_produit]):
                zones.append(f"{l.ref_produit} à vérifier ({ecart}) : « {l.entendu} ».")
        else:
            zones.append(f"Produit hors catalogue écarté : {l.ref_produit} (« {l.entendu} »).")
    codes = []
    for c in extrait.majorations_chantier:
        if c in majorations and c not in codes:
            codes.append(c)
        elif c not in majorations:
            zones.append(f"Majoration inconnue écartée : {c}.")
    if extrait.logement_plus_2ans is None and not extrait.local_pro:
        zones.append("Âge du logement non précisé : TVA calculée pour un logement de plus de 2 ans, à confirmer.")
    client = extrait.client.strip()
    if not client:
        zones.append("Nom du client non entendu : à compléter.")
    return DevisVocal(
        client=client or "Client à préciser", ville=extrait.ville.strip(), objet=extrait.objet.strip(),
        lignes=lignes, majorations_chantier=codes,
        logement_plus_2ans=True if extrait.logement_plus_2ans is None else extrait.logement_plus_2ans,
        local_pro=bool(extrait.local_pro), zones_ombre=zones,
    )
