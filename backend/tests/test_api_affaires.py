"""API du suivi commercial : clients, affaires (pipeline) et notes."""
import pytest



def _affaire(client, nom="Durand", titre="Fenêtres salon", **extra):
    r = client.post("/api/affaires", json={"client_nom": nom, "titre": titre, "ville": "Caen", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_creer_affaire_cree_le_client(client):
    a = _affaire(client, type_client="sci")
    assert a["client_nom"] == "Durand" and a["phase"] == "contact" and a["nb_notes"] == 0
    assert a["logement_plus_2ans"] is None
    c = client.get(f"/api/clients/{a['client_id']}").json()
    assert c["type_client"] == "sci"
    # un second dossier pour le même client réutilise la fiche
    b = _affaire(client, titre="Porte garage")
    assert b["client_id"] == a["client_id"]


def test_changer_phase(client):
    a = _affaire(client)
    r = client.patch(f"/api/affaires/{a['id']}/phase", json={"phase": "devis_a_faire"})
    assert r.status_code == 200 and r.json()["phase"] == "devis_a_faire"
    assert client.patch(f"/api/affaires/{a['id']}/phase", json={"phase": "gagne"}).status_code == 422


def test_ajouter_note_saisie(client):
    a = _affaire(client)
    r = client.post(f"/api/affaires/{a['id']}/notes", json={"texte": "3 fenêtres PVC", "origine": "saisie"})
    assert r.status_code == 201
    n = r.json()
    assert n["origine"] == "saisie" and n["affaire_id"] == a["id"]
    d = client.get(f"/api/affaires/{a['id']}").json()
    assert [x["texte"] for x in d["notes"]] == ["3 fenêtres PVC"] and d["nb_notes"] == 1
    assert client.put(f"/api/notes/{n['id']}", json={"texte": "4 fenêtres PVC"}).json()["texte"] == "4 fenêtres PVC"
    assert client.delete(f"/api/notes/{n['id']}").status_code == 204
    assert client.get(f"/api/affaires/{a['id']}").json()["notes"] == []


def test_note_vide_ou_origine_inconnue_refusee(client):
    a = _affaire(client)
    assert client.post(f"/api/affaires/{a['id']}/notes", json={"texte": "", "origine": "saisie"}).status_code == 422
    assert client.post(f"/api/affaires/{a['id']}/notes", json={"texte": "x", "origine": "fax"}).status_code == 422


def test_modifier_contexte_partiel(client):
    a = _affaire(client)
    client.patch(f"/api/affaires/{a['id']}/contexte", json={"etage": 3})
    r = client.patch(f"/api/affaires/{a['id']}/contexte", json={"logement_plus_2ans": True})
    assert r.json()["logement_plus_2ans"] is True and r.json()["etage"] == 3
    # renvoyer null remet le champ à « inconnu »
    r = client.patch(f"/api/affaires/{a['id']}/contexte", json={"etage": None})
    assert r.json()["etage"] is None and r.json()["logement_plus_2ans"] is True


def test_detail_client_liste_ses_affaires(client):
    a = _affaire(client)
    _affaire(client, titre="Volets")
    c = client.get(f"/api/clients/{a['client_id']}").json()
    assert sorted(x["titre"] for x in c["affaires"]) == ["Fenêtres salon", "Volets"]


def test_affaire_inconnue_404(client):
    r = client.get("/api/affaires/999")
    assert r.status_code == 404 and r.json()["detail"] == "Affaire introuvable : 999"
    assert client.get("/api/clients/999").status_code == 404
    assert client.put("/api/notes/999", json={"texte": "x"}).status_code == 404


# ---------- Suppression d'une affaire (#48) ----------
def _affaire_avec_devis(client):
    a = _affaire(client, nom="Mme Efface", titre="2 fenêtres PVC")
    client.post(f"/api/affaires/{a['id']}/notes", json={"texte": "2 fenêtres", "origine": "saisie"})
    d = client.post(f"/api/affaires/{a['id']}/devis", json={
        "pre_devis": {"lignes": [{"ref_produit": "PVC-FEN-CONF-04", "quantite": 2}]},
        "notes_ids": [], "objet": "Fenêtres", "contexte": {"logement_plus_2ans": True, "local_pro": False}})
    assert d.status_code == 201, d.text
    return a, d.json()["numero"]  # le devis assisté part au statut « envoyé »


def _remettre_en_brouillon(client, numero):
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "brouillon"}).status_code == 200


def test_supprimer_affaire_avec_notes_brouillon_et_pose(client, db):
    from sqlalchemy import func, select

    from app.models import Devis, DevisLigne, Note, PlanningPose
    a, numero = _affaire_avec_devis(client)
    _remettre_en_brouillon(client, numero)
    db.add(PlanningPose(affaire_id=a["id"], client_nom="Mme Efface"))
    db.commit()

    assert client.delete(f"/api/affaires/{a['id']}").status_code == 204
    assert client.get(f"/api/affaires/{a['id']}").status_code == 404
    assert client.get(f"/api/devis/{numero}").status_code == 404
    compte = lambda m, col, v: db.scalar(select(func.count()).select_from(m).where(col == v))  # noqa: E731
    assert compte(Note, Note.affaire_id, a["id"]) == 0
    assert compte(Devis, Devis.affaire_id, a["id"]) == 0
    assert compte(PlanningPose, PlanningPose.affaire_id, a["id"]) == 0
    assert db.scalar(select(func.count()).select_from(DevisLigne).where(
        DevisLigne.devis_id.not_in(select(Devis.id)))) == 0
    # le client reste
    assert client.get(f"/api/clients/{a['client_id']}").json()["affaires"] == []


@pytest.mark.parametrize("statut, mot", [("envoye", "envoyé"), ("en_attente", "en attente"),
                                         ("relance", "relancé"), ("signe", "signé")])
def test_supprimer_affaire_refusee_si_devis_envoye_ou_signe(client, statut, mot):
    a, numero = _affaire_avec_devis(client)
    if statut != "envoye":
        assert client.patch(f"/api/devis/{numero}/statut", json={"statut": statut}).status_code == 200
    r = client.delete(f"/api/affaires/{a['id']}")
    assert r.status_code == 409
    assert r.json()["detail"] == f"Suppression refusée : le devis {numero} est {mot}."
    d = client.get(f"/api/affaires/{a['id']}").json()
    assert len(d["notes"]) == 1 and [x["numero"] for x in d["devis"]] == [numero]


def test_supprimer_affaire_avec_devis_refuse_autorisee(client):
    a, numero = _affaire_avec_devis(client)
    assert client.patch(f"/api/devis/{numero}/statut", json={"statut": "refuse"}).status_code == 200
    assert client.delete(f"/api/affaires/{a['id']}").status_code == 204
    assert client.get(f"/api/devis/{numero}").status_code == 404


def test_refus_ne_supprime_rien_meme_un_brouillon_numerote_avant(client, db):
    """Tout est contrôlé avant de supprimer quoi que ce soit : le brouillon reste, comme la note et la pose."""
    from app.models import PlanningPose
    a, brouillon = _affaire_avec_devis(client)
    _remettre_en_brouillon(client, brouillon)
    envoye = client.post(f"/api/affaires/{a['id']}/devis", json={
        "pre_devis": {"lignes": [{"ref_produit": "PVC-FEN-CONF-04", "quantite": 1}]},
        "notes_ids": [], "objet": "Fenêtre", "contexte": {"logement_plus_2ans": True, "local_pro": False}}).json()["numero"]
    assert brouillon < envoye
    db.add(PlanningPose(affaire_id=a["id"], client_nom="Mme Efface"))
    db.commit()

    assert client.delete(f"/api/affaires/{a['id']}").status_code == 409
    db.expire_all()
    d = client.get(f"/api/affaires/{a['id']}").json()
    assert sorted(x["numero"] for x in d["devis"]) == [brouillon, envoye] and len(d["notes"]) == 1
    assert db.query(PlanningPose).filter_by(affaire_id=a["id"]).count() == 1


def test_supprimer_affaire_inconnue(client):
    assert client.delete("/api/affaires/9999").status_code == 404


def test_statuts_bloquants_alignes_sur_le_module_devis():
    from app.domaines.affaires.service import STATUTS_BLOQUANTS
    from app.domaines.devis.service import STATUTS_ENVOYES
    assert set(STATUTS_BLOQUANTS) == set(STATUTS_ENVOYES)
