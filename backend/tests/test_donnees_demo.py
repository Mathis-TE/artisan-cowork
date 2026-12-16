"""Nettoyage des données de Bruno par scripts/generer_donnees_demo.py (issue #15)."""
import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = RACINE / "scripts" / "generer_donnees_demo.py"

pytestmark = pytest.mark.skipif(not (RACINE / "data").is_dir(), reason="dossier data/ absent (image Docker)")


@pytest.fixture(scope="module")
def g():
    spec = importlib.util.spec_from_file_location("generer_donnees_demo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(("brut", "attendu"), [
    ("28/11/2026", date(2026, 11, 28)),
    ("28-11-26", date(2026, 11, 28)),
    ("28/11/26", date(2026, 11, 28)),
    ("3/2", date(2026, 2, 3)),  # sans année -> 2026
    ("", None),
    ("bientôt", None),
])
def test_dates_du_suivi(g, brut, attendu):
    assert g.date_suivi(brut) == attendu


@pytest.mark.parametrize(("brut", "attendu"), [
    ("7 920 €", 7920.0), ("1234,50", 1234.5), (850, 850.0), (None, None), ("", None),
])
def test_montants(g, brut, attendu):
    assert g.nombre(brut) == attendu


@pytest.mark.parametrize(("brut", "attendu"), [
    ("signé", ("signe", None)), ("OK", ("signe", None)), ("envoyé", ("envoye", None)),
    ("relancé 2x", ("relance", 2)), ("relance", ("relance", 1)), ("en attente", ("en_attente", None)),
    ("SIGNE", ("signe", None)), ("ok", ("signe", None)),
    ("à refaire", ("brouillon", None)), ("perdu", ("refuse", None)), ("", ("en_attente", None)),
])
def test_statuts(g, brut, attendu):
    assert g.statut_suivi(brut) == attendu


def test_statut_inconnu_refuse(g):
    with pytest.raises(ValueError):
        g.statut_suivi("peut-être")


def test_relances_tva_numeros_clients(g):
    assert [g.relances(v) for v in ("", "x", "oui", "2")] == [0, 1, 1, 2]
    assert [g.tva_suivi(v) for v in ("5,5%", "10 %", "20", "?")] == [5.5, 10.0, 20.0, None]
    assert g.numero_canonique("D7") == "D2026-007"
    assert g.numero_canonique("2026/45") == "D2026-045"
    assert g.numero_canonique("D2026-001") == "D2026-001"
    assert g.nom_client("MME PASQUIER") == "Mme Pasquier"


def test_suivi_complet_sans_doublon(g):
    devis, doublons = g.lire_suivi()
    numeros = [d["numero"] for d in devis]
    assert len(numeros) == len(set(numeros)), "un numéro de devis apparaît deux fois"
    assert doublons, "les doublons du fichier source doivent être signalés"
    statuts = {"brouillon", "envoye", "en_attente", "relance", "signe", "refuse"}  # = StatutDevis de l'API
    assert {d["statut"] for d in devis} <= statuts


def test_quatre_notes_de_chantier(g):
    assert len(g.lire_notes()) == 4


def test_demo_json_a_jour(g, tmp_path, monkeypatch):
    """demo.json commité = sortie du script : sinon relancer python scripts/generer_donnees_demo.py."""
    sortie = tmp_path / "demo.json"
    monkeypatch.setattr(g, "SORTIE", sortie)
    monkeypatch.setattr(g, "RACINE", tmp_path)  # pour le message affiché par main()
    g.main()
    attendu = json.loads((RACINE / "frontend" / "src" / "data" / "demo.json").read_text(encoding="utf-8"))
    obtenu = json.loads(sortie.read_text(encoding="utf-8"))
    obtenu.pop("genereLe"), attendu.pop("genereLe")  # horodatage de génération
    assert obtenu == attendu
