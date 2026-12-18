"""Crée les affaires de démonstration à partir des notes de chantier de Bruno (data/05-Notes-de-chantier).

Idempotent : ne fait rien si une affaire existe déjà. Seul le contexte écrit noir sur blanc est renseigné ;
le reste reste inconnu (None) et sera demandé à Bruno au moment du devis.
"""
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Affaire, Client, Note
from .referentiel import chemin_referentiel

AFFAIRES_NOTES = {
    "note_01.txt": {"client": "Gaudin", "type_client": "particulier", "titre": "Baie alu et fenêtre cuisine"},
    "note_02.txt": {"client": "Pasquier", "type_client": "particulier", "titre": "4 fenêtres PVC, appartement",
                    "etage": 3, "sans_ascenseur": True, "budget_ht": 6000.0},
    "note_03.txt": {"client": "SCI Tilleuls", "type_client": "sci", "titre": "6 logements, fenêtres alu et portes"},
    "note_04.txt": {"client": "Rouxel", "type_client": "particulier", "titre": "Porte d'entrée et volets bois"},
}


def dossier_notes_defaut() -> Path | None:
    """Dossier des notes de chantier, à côté du référentiel Excel, ou None s'il est introuvable."""
    try:
        return chemin_referentiel().parent / "05-Notes-de-chantier"
    except FileNotFoundError:
        return None


def texte_note(brut: str) -> str:
    """Retire l'en-tête « [DONNÉES FICTIVES …] » et les lignes vides de tête."""
    lignes = brut.splitlines()
    if lignes and lignes[0].startswith("[DONNÉES FICTIVES"):
        lignes = lignes[1:]
    return "\n".join(lignes).strip()


def seed_affaires(db: Session, dossier_notes: Path | None = None) -> int:
    """Crée une affaire, son client et sa note pour chaque fichier de AFFAIRES_NOTES. Renvoie le nombre d'affaires
    créées.
    """
    dossier = dossier_notes or dossier_notes_defaut()
    if dossier is None or not dossier.is_dir() or db.scalar(select(Affaire.id).limit(1)):
        return 0
    crees = 0
    for fichier, infos in AFFAIRES_NOTES.items():
        chemin = dossier / fichier
        if not chemin.exists():
            continue
        infos = dict(infos)
        client = db.scalar(select(Client).where(Client.nom == infos["client"])) or Client(
            nom=infos.pop("client"), type_client=infos.pop("type_client"))
        infos.pop("client", None), infos.pop("type_client", None)
        affaire = Affaire(client=client, phase="visite", **infos)
        affaire.notes.append(Note(origine="fichier", fichier=fichier,
                                  texte=texte_note(chemin.read_text(encoding="utf-8"))))
        db.add(affaire)
        crees += 1
    db.commit()
    return crees
