from datetime import date

from app.engine.alerts import alerte_accord
from app.models import Accord
from sqlalchemy import select


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_referentiel_charge(client):
    assert len(client.get("/api/produits").json()) == 14
    assert len(client.get("/api/regles").json()) == 9
    assert len(client.get("/api/accords").json()) == 5


def test_accord_millet_expire_est_critique(client):
    alertes = client.get("/api/alertes", params={"aujourdhui": "2026-12-15"}).json()
    millet = [a for a in alertes if "Millet" in a["titre"]]
    assert millet and millet[0]["severite"] == "critique"


def test_paliers_accords(db):
    kl = next(a for a in db.scalars(select(Accord)) if a.fournisseur.nom == "K-Line")  # fin 2026-12-31
    assert alerte_accord(kl, date(2026, 12, 25))["palier"] == "J-7"
    assert alerte_accord(kl, date(2026, 12, 15))["palier"] == "J-30"
    assert alerte_accord(kl, date(2026, 11, 15))["palier"] == "J-60"
    assert alerte_accord(kl, date(2026, 6, 1)) is None


def test_pre_devis_baie_acces_difficile(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}],
        "majorations_chantier": ["MAJ-CHNT-ACCES-08"],
    })
    assert r.status_code == 200
    b = r.json()
    assert b["lignes"][0]["code_regle_tva"] == "RGE-BAIE-02"
    assert float(b["total_ht"]) == 1754.63  # 1470 + 284,63
    assert any("278-0 bis A" in m or "Qualibat" in m for m in b["mentions_obligatoires"])


def test_pre_devis_alerte_hors_accord(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "BOIS-FEN-MELEZE-13", "quantite": 1}]})
    assert any("Millet" in a for a in r.json()["alertes"])


def test_produit_inconnu_et_majoration_inconnue(client):
    assert client.post("/api/pre-devis/calculer", json={"lignes": [{"ref_produit": "NOPE", "quantite": 1}]}).status_code == 404
    r = client.post("/api/pre-devis/calculer", json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1, "majorations": ["XXX"]}]})
    assert r.status_code == 422


def test_garde_fou_validation_avant_envoi(client):
    c = client.post("/api/devis", json={"client": "M. Test", "ville": "Angers", "objet": "Baie",
                    "pre_devis": {"lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]}})
    assert c.status_code == 201
    numero = c.json()["numero"]
    assert c.json()["statut"] == "brouillon" and c.json()["attestation_tva"] == "a_fournir"
    # envoi bloqué tant que Bruno n'a pas validé
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "envoye"}).status_code == 409
    assert client.post(f"/api/devis/{numero}/valider").json()["valide_par_bruno"] is True
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "envoye"}).json()["statut"] == "envoye"


def test_detail_devis_pour_document(client):
    c = client.post("/api/devis", json={"client": "Mme Dupont", "ville": "Angers", "objet": "Baie", "pre_devis": {
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}],
        "majorations_chantier": ["MAJ-CHNT-ACCES-08"]}}).json()
    d = client.get(f"/api/devis/{c['numero']}").json()
    assert d["client"] == "Mme Dupont" and len(d["lignes"]) == 1
    l = d["lignes"][0]
    assert l["majoration"]["codes"] == ["MAJ-CHNT-ACCES-08"]
    # pose de base + majoration = pose totale ; totaux identiques au devis enregistré
    assert float(l["montant_pose_base_ht"]) + float(l["majoration"]["montant_ht"]) == float(l["total_pose_ht"])
    assert d["total_ttc"] == c["total_ttc"]
    assert sum(float(t["base"]) for t in d["tva"]) == float(d["total_ht"])
    assert d["mentions_obligatoires"]
    assert client.get("/api/devis/INCONNU").status_code == 404
