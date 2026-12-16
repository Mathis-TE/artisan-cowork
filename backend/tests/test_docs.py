"""Documentation du dépôt (issues #8 et #35) : les documents existent et les liens du README marchent."""
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not (RACINE / "docs").is_dir(), reason="docs/ absent (image Docker)")


@pytest.mark.parametrize("doc", [
    "docs/cahier_des_charges_fonctionnel.md",
    "docs/modelisation_et_architecture.md",
    "docs/ontologie_graphe.md",
    "docs/charte_graphique.md",
    "docs/copilote.md",
    "README.md",
])
def test_document_present(doc):
    chemin = RACINE / doc
    assert chemin.is_file() and chemin.stat().st_size > 200


def test_liens_relatifs_du_readme():
    readme = (RACINE / "README.md").read_text(encoding="utf-8")
    for cible in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", readme):
        if cible.startswith(("http://", "https://", "mailto:")):
            continue
        assert (RACINE / cible).exists(), f"lien cassé dans le README : {cible}"


@pytest.mark.xfail(reason="À faire : issue #35 (README du rendu : architecture, limites connues)", strict=False)
def test_readme_du_rendu():
    readme = (RACINE / "README.md").read_text(encoding="utf-8").lower()
    for section in ("architecture", "limites"):
        assert f"## {section}" in readme or f"# {section}" in readme, section
