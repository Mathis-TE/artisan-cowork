"""API du suivi commercial : clients, affaires (pipeline) et notes."""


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
