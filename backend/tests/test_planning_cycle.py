"""Planning sur la plateforme : poses modifiables, affaire signée -> poses à planifier, devis et affaire liés."""
import pytest


@pytest.fixture()
def affaire_devisee(client):
    a = client.post("/api/affaires", json={"client_nom": "Mme Pose", "titre": "2 fenêtres PVC", "ville": "Angers"}).json()
    d = client.post(f"/api/affaires/{a['id']}/devis", json={
        "pre_devis": {"lignes": [{"ref_produit": "PVC-FEN-CONF-04", "quantite": 2},
                                 {"ref_produit": "KL-BAIE-ALU-02", "quantite": 1}]},
        "notes_ids": [], "objet": "Fenêtres", "contexte": {"logement_plus_2ans": True, "local_pro": False}})
    assert d.status_code == 201, d.text
    return a["id"], d.json()["numero"]


def _poses(client, affaire_id=None):
    poses = client.get("/api/crm/planning").json()["poses"]
    return [p for p in poses if affaire_id is None or p["affaire_id"] == affaire_id]


def test_devis_signe_signe_l_affaire_et_cree_les_poses(client, affaire_devisee):
    aid, numero = affaire_devisee
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "signe"}).status_code == 200
    assert client.get(f"/api/affaires/{aid}").json()["phase"] == "signe"
    poses = _poses(client, aid)
    assert len(poses) == 2
    assert all(p["semaine"] == "" and p["heures_reelles"] is None and p["client_nom"] == "Mme Pose" for p in poses)
    assert all(p["heures_prevues"] > 0 for p in poses)


def test_affaire_signee_signe_son_devis_sans_doubler_les_poses(client, affaire_devisee):
    aid, numero = affaire_devisee
    client.patch(f"/api/affaires/{aid}/phase", json={"phase": "signe"})
    assert client.get(f"/api/devis/{numero}").json()["statut"] == "signe"
    client.patch(f"/api/devis/{numero}/statut", json={"statut": "signe"})
    assert len(_poses(client, aid)) == 2


def test_devis_refuse_perd_l_affaire(client, affaire_devisee):
    aid, numero = affaire_devisee
    client.patch(f"/api/devis/{numero}/statut", json={"statut": "refuse"})
    assert client.get(f"/api/affaires/{aid}").json()["phase"] == "perdu"
    assert _poses(client, aid) == []


def test_affaire_perdue_perd_son_devis(client, affaire_devisee):
    aid, numero = affaire_devisee
    client.patch(f"/api/affaires/{aid}/phase", json={"phase": "perdu"})
    assert client.get(f"/api/devis/{numero}").json()["statut"] == "refuse"


def test_ajouter_planifier_et_cloturer_une_pose(client):
    r = client.post("/api/crm/planning/poses", json={"client_nom": "M. Test", "ouvrage": "Volet roulant",
                                                     "heures_prevues": 4, "semaine": "S51", "jour": "lundi",
                                                     "equipe": "Équipe A"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = client.put(f"/api/crm/planning/poses/{pid}", json={**r.json(), "heures_reelles": 5.5,
                                                            "note_incident": "SAV : moteur à reprendre"})
    assert r.status_code == 200 and r.json()["heures_reelles"] == 5.5
    p = client.get("/api/crm/planning").json()
    (pose,) = [x for x in p["poses"] if x["id"] == pid]
    assert pose["ecart_heures"] == 1.5 and p["resume"]["nb_incidents_sav"] == 1


@pytest.mark.parametrize("champ,valeur", [("ouvrage", ""), ("heures_prevues", -1), ("heures_reelles", -2)])
def test_pose_invalide_422(client, champ, valeur):
    corps = {"client_nom": "M. Test", "ouvrage": "Volet", "heures_prevues": 4, champ: valeur}
    assert client.post("/api/crm/planning/poses", json=corps).status_code == 422


def test_supprimer_une_pose(client):
    pid = client.post("/api/crm/planning/poses", json={"client_nom": "M. Test", "ouvrage": "Volet",
                                                       "heures_prevues": 4}).json()["id"]
    assert client.delete(f"/api/crm/planning/poses/{pid}").status_code == 204
    assert client.delete(f"/api/crm/planning/poses/{pid}").status_code == 404


def test_l_affaire_expose_le_total_ht_de_son_dernier_devis(client, affaire_devisee):
    """Le pipeline additionne les devis signés : le montant réel, pas le budget évoqué dans les notes."""
    aid, numero = affaire_devisee
    total = client.get(f"/api/devis/{numero}").json()["total_ht"]
    affaire = next(a for a in client.get("/api/affaires").json() if a["id"] == aid)
    assert float(affaire["devis_total_ht"]) == float(total) > 0
    sans_devis = client.post("/api/affaires", json={"client_nom": "Sans Devis", "titre": "Visite"}).json()
    assert sans_devis["devis_total_ht"] is None
