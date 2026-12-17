"""Affaires, clients et notes : tables et chargement initial depuis les notes de chantier."""
import pytest
from sqlalchemy import create_engine, inspect, select, text

from app.database import Base, ajouter_colonnes_manquantes
from app.models import Affaire, Client, Note
from app.imports.referentiel import chemin_referentiel
from app.imports.affaires import seed_affaires

DOSSIER_NOTES = chemin_referentiel().parent / "05-Notes-de-chantier"
avec_notes = pytest.mark.skipif(not DOSSIER_NOTES.is_dir(), reason="notes de chantier absentes")


@avec_notes
def test_seed_cree_quatre_affaires_avec_leur_note(db):
    assert seed_affaires(db, DOSSIER_NOTES) == 4
    assert len(db.scalars(select(Affaire)).all()) == 4
    pasquier = db.scalar(select(Affaire).join(Client).where(Client.nom == "Pasquier"))
    assert pasquier.phase == "visite"
    assert pasquier.etage == 3 and pasquier.sans_ascenseur is True
    assert pasquier.logement_plus_2ans is None
    (note,) = pasquier.notes
    assert note.origine == "fichier"
    assert "SANS ascenseur" in note.texte
    assert "DONNÉES FICTIVES" not in note.texte


@avec_notes
def test_seed_idempotent(db):
    seed_affaires(db, DOSSIER_NOTES)
    assert seed_affaires(db, DOSSIER_NOTES) == 0


def test_seed_sans_dossier_ne_fait_rien(db, tmp_path):
    assert seed_affaires(db, tmp_path / "absent") == 0


def test_contexte_inconnu_par_defaut(db):
    c = Client(nom="Test")
    a = Affaire(client=c, titre="Essai")
    db.add(a)
    db.commit()
    assert a.phase == "contact"
    assert a.logement_plus_2ans is None and a.local_pro is None and a.depose_integrale is None
    assert db.scalars(select(Note)).all() == []


def test_ajouter_colonnes_sur_devis_existant():
    eng = create_engine("sqlite://")
    with eng.begin() as cx:
        cx.execute(text("CREATE TABLE devis (id INTEGER PRIMARY KEY, numero VARCHAR)"))
    Base.metadata.create_all(eng)
    ajouter_colonnes_manquantes(eng)
    colonnes = {c["name"] for c in inspect(eng).get_columns("devis")}
    assert {"affaire_id", "notes_ids"} <= colonnes
