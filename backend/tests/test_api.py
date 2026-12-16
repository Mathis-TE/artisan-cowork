from datetime import date

from app.engine.alerts import alerte_accord
from app.models import Accord, Devis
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


BAIE = {"lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]}


def _creer(client, **kw):
    corps = {"client": "M. Crud", "ville": "Angers", "objet": "Baie", "pre_devis": BAIE} | kw
    r = client.post("/api/devis", json=corps)
    assert r.status_code == 201
    return r.json()


def test_modifier_devis_rechiffre_et_retire_la_validation(client):
    c = _creer(client)
    client.post(f"/api/devis/{c['numero']}/valider")
    r = client.put(f"/api/devis/{c['numero']}", json={
        "client": "M. Crud modifié", "ville": "Tours", "objet": "Baie + VR",
        "pre_devis": {"lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 2},
                                 {"ref_produit": "VR-ELEC-SOMFY-09", "quantite": 3}],
                      "majorations_chantier": ["MAJ-CHNT-ACCES-08"], "logement_plus_2ans": False}})
    assert r.status_code == 200
    m = r.json()
    assert m["numero"] == c["numero"] and m["client"] == "M. Crud modifié"
    assert m["valide_par_bruno"] is False  # un devis modifié se revalide
    assert m["logement_plus_2ans"] is False
    assert float(m["total_ttc"]) > float(c["total_ttc"])
    d = client.get(f"/api/devis/{c['numero']}").json()
    assert [l["quantite"] for l in d["lignes"]] == [2, 3]
    assert all(l["majorations"] == ["MAJ-CHNT-ACCES-08"] for l in d["lignes"])
    assert client.put("/api/devis/INCONNU", json={"client": "x", "pre_devis": BAIE}).status_code == 404


def test_devis_envoye_ni_modifiable_ni_supprimable(client):
    c = _creer(client)
    client.post(f"/api/devis/{c['numero']}/valider")
    client.patch(f"/api/devis/{c['numero']}/statut", json={"statut": "envoye"})
    assert client.put(f"/api/devis/{c['numero']}", json={"client": "x", "pre_devis": BAIE}).status_code == 409
    assert client.delete(f"/api/devis/{c['numero']}").status_code == 409
    r = client.patch(f"/api/devis/{c['numero']}/statut", json={"statut": "relance"})
    assert r.json()["nb_relances"] == 1


def test_supprimer_devis_et_numero_jamais_reattribue(client):
    a, b = _creer(client), _creer(client)
    assert client.delete(f"/api/devis/{a['numero']}").status_code == 204
    assert client.get(f"/api/devis/{a['numero']}").status_code == 404
    assert client.delete(f"/api/devis/{a['numero']}").status_code == 404
    c = _creer(client)
    assert c["numero"] not in (a["numero"], b["numero"])
    assert [d["numero"] for d in client.get("/api/devis").json()].count(b["numero"]) == 1


def test_suivi_attestation_tva(client):
    c = _creer(client)
    assert c["attestation_tva"] == "a_fournir"
    r = client.patch(f"/api/devis/{c['numero']}/attestation", json={"attestation_tva": "fournie"})
    assert r.json()["attestation_tva"] == "fournie"
    # la modification garde l'attestation reçue tant qu'une ligne reste à 5,5 %
    assert client.put(f"/api/devis/{c['numero']}", json={"client": "x", "pre_devis": BAIE}).json()["attestation_tva"] == "fournie"
    sans_tva_reduite = client.put(f"/api/devis/{c['numero']}", json={
        "client": "x", "pre_devis": BAIE | {"local_pro": True, "logement_plus_2ans": False}}).json()
    assert sans_tva_reduite["attestation_tva"] == "non_applicable"
    assert client.patch(f"/api/devis/{c['numero']}/attestation", json={"attestation_tva": "fournie"}).status_code == 409


def test_pre_devis_multi_taux_sci_tilleuls_et_remise_fournisseur(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "logement_plus_2ans": True,
        "local_pro": False,
        "lignes": [
            {"ref_produit": "KL-FEN-ALU-01", "quantite": 2},
            {"ref_produit": "KL-BAIE-ALU-02", "quantite": 1, "local_pro": True},
        ],
    })
    assert r.status_code == 200
    b = r.json()
    l_fen, l_baie = b["lignes"]
    assert l_fen["code_regle_tva"] == "RGE-FEN-01"
    assert float(l_fen["taux_tva"]) == 5.5
    assert any("Sw >= 0.3" in res for res in l_fen["reserves_tva"])
    assert float(l_fen["prix_achat_net_ht"]) == 386.40  # 420 x 0.92 (remise K-Line 8 %)
    assert float(l_fen["taux_marge_reelle_pct"]) == 36.55  # (609 - 386.40) / 609 x 100
    assert l_baie["code_regle_tva"] == "TVA-NEUF-AGENC-06"
    assert float(l_baie["taux_tva"]) == 20.0
    assert [float(t["taux"]) for t in b["tva"]] == [5.5, 20.0]


def test_attestation_et_mention_tva_10_pct(client):
    # VR-SOLAIRE-BUB-08 a Delta R = 0.22 (seuil strict > 0.22) -> TVA 10 % (TVA-RENO-STD-05)
    pre = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "VR-SOLAIRE-BUB-08", "quantite": 1}],
    })
    assert pre.status_code == 200
    pb = pre.json()
    assert pb["lignes"][0]["code_regle_tva"] == "TVA-RENO-STD-05"
    assert any("279-0 bis" in m or "10%" in m for m in pb["mentions_obligatoires"])

    c = client.post("/api/devis", json={
        "client": "M. Volet", "ville": "Angers", "objet": "Volet solaire",
        "pre_devis": {"lignes": [{"ref_produit": "VR-SOLAIRE-BUB-08", "quantite": 1}]},
    })
    assert c.status_code == 201
    assert c.json()["attestation_tva"] == "a_fournir"
    detail = client.get(f"/api/devis/{c.json()['numero']}").json()
    assert any("279-0 bis" in m or "10%" in m for m in detail["mentions_obligatoires"])

    # Agencement 20 % uniquement -> attestation non_applicable
    c20 = client.post("/api/devis", json={
        "client": "Mme Dressing", "ville": "Angers", "objet": "Dressing",
        "pre_devis": {"lignes": [{"ref_produit": "AGENC-DRESSING-10", "quantite": 1}]},
    })
    assert c20.status_code == 201
    assert c20.json()["attestation_tva"] == "non_applicable"


def test_alertes_bloquantes_hors_catalogue_et_budget_cible(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}],
        "hors_catalogue": ["Verrière acier sur mesure 3m x 2m"],
        "budget_cible_ttc": "1000.00",
    })
    assert r.status_code == 200
    b = r.json()
    assert len(b["alertes_bloquantes"]) == 1
    assert "Verrière acier sur mesure 3m x 2m" in b["alertes_bloquantes"][0]
    assert any("hors catalogue" in a.lower() for a in b["alertes"])
    assert any("budget cible" in a.lower() for a in b["alertes"])


def test_suggestion_equivalent_partenaire_actif_millet(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "BOIS-FEN-MELEZE-13", "quantite": 1}],
    })
    assert r.status_code == 200
    b = r.json()
    assert any("Millet" in a for a in b["alertes"])
    assert len(b["suggestions_equivalents"]) == 1
    sugg = b["suggestions_equivalents"][0]
    assert "BOIS-FEN-MELEZE-13" in sugg
    assert any(ref in sugg for ref in ("KL-FEN-ALU-01", "PVC-FEN-CONF-04", "BOIS-FEN-CHENE-06"))


def test_machine_a_etats_devis_et_relances(client):
    c = client.post("/api/devis", json={
        "client": "M. Workflow", "ville": "Angers", "objet": "Porte",
        "pre_devis": {"lignes": [{"ref_produit": "KL-PORTE-ALU-03", "quantite": 1}]},
    }).json()
    num = c["numero"]

    # Validation par Bruno obligatoire avant envoi
    assert client.patch(f"/api/devis/{num}/statut", json={"statut": "envoye"}).status_code == 409
    assert client.post(f"/api/devis/{num}/valider").status_code == 200

    # Transition interdite : brouillon -> signe directement
    assert client.patch(f"/api/devis/{num}/statut", json={"statut": "signe"}).status_code == 409

    # Flux nominal : brouillon -> envoye -> relance (x2) -> signe
    assert client.patch(f"/api/devis/{num}/statut", json={"statut": "envoye"}).json()["statut"] == "envoye"
    r1 = client.patch(f"/api/devis/{num}/statut", json={"statut": "relance"})
    assert r1.status_code == 200 and r1.json()["nb_relances"] == 1
    r2 = client.patch(f"/api/devis/{num}/statut", json={"statut": "relance"})
    assert r2.status_code == 200 and r2.json()["nb_relances"] == 2
    assert client.patch(f"/api/devis/{num}/statut", json={"statut": "signe"}).json()["statut"] == "signe"

    # État terminal : signe -> brouillon refusé (409)
    assert client.patch(f"/api/devis/{num}/statut", json={"statut": "brouillon"}).status_code == 409


def test_numerotation_devis_sans_collision_apres_suppression(client, db):
    payload = {
        "client": "M. Numero", "ville": "Angers", "objet": "Test",
        "pre_devis": {"lignes": [{"ref_produit": "KL-FEN-ALU-01", "quantite": 1}]},
    }
    d1 = client.post("/api/devis", json=payload).json()
    d2 = client.post("/api/devis", json=payload).json()
    assert d1["numero"] != d2["numero"]

    # Supprimer le 1er devis ne doit pas provoquer de collision de numéro sur le suivant
    premier = db.scalar(select(Devis).where(Devis.numero == d1["numero"]))
    db.delete(premier)
    db.commit()

    d3 = client.post("/api/devis", json=payload)
    assert d3.status_code == 201
    assert d3.json()["numero"] not in (d1["numero"], d2["numero"])


def test_surcharge_coef_marge_manuel_api(client):
    r = client.post("/api/pre-devis/calculer", params={"aujourdhui": "2026-12-15"}, json={
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1, "coef_marge_manuel": "1.60"}],
    })
    assert r.status_code == 200
    l = r.json()["lignes"][0]
    assert float(l["coef_marge_applique"]) == 1.60
    assert float(l["pu_vente_ht"]) == 1568.00
    assert float(l["pu_vente_bruno_ht"]) == 1580.65


def test_statuts_nettoyes(client):
    """« perdu » est devenu « refusé », « à refaire » a disparu (ramené au brouillon)."""
    numero = client.post("/api/devis", json={"client": "M. Test", "pre_devis": {
        "lignes": [{"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]}}).json()["numero"]
    for ancien in ("perdu", "a_refaire"):
        assert client.patch(f"/api/devis/{numero}/statut", json={"statut": ancien}).status_code == 422
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "refuse"}).json()["statut"] == "refuse"
    assert client.delete(f"/api/devis/{numero}").status_code == 204  # un devis refusé jamais envoyé se supprime


def test_migration_des_anciens_statuts():
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import StaticPool

    from app.database import normaliser_statuts

    eng = create_engine("sqlite://", poolclass=StaticPool)
    with eng.begin() as cx:
        cx.execute(text("CREATE TABLE devis (numero TEXT, statut TEXT)"))
        cx.execute(text("INSERT INTO devis VALUES ('A', 'perdu'), ('B', 'a_refaire'), ('C', 'signe')"))
    normaliser_statuts(eng)
    with eng.connect() as cx:
        assert dict(cx.execute(text("SELECT numero, statut FROM devis")).all()) == {
            "A": "refuse", "B": "brouillon", "C": "signe"}
