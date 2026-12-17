"""Devis assisté : notes -> extraction (LLM simulé) -> chiffrage par le moteur -> validation rattachée à l'affaire."""
import pytest

from app.copilote.extraction_notes import QUESTION_LOGEMENT, ExtractionLLM, FaitExtrait, LigneExtraite
from app.main import app
from app.dependances import chat_optionnel

INCONNU = FaitExtrait(valeur=None)


class FauxChat:
    """Imite chat.with_structured_output(ExtractionLLM).invoke(prompt)."""

    def __init__(self, resultat=None, erreur=None):
        self.resultat, self.erreur, self.prompts = resultat, erreur, []

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if self.erreur:
            raise self.erreur
        return self.resultat


def extraction(lignes=(("PVC-FEN-CONF-04", 4),), **contexte):
    base = dict(logement_plus_2ans=INCONNU, local_pro=INCONNU, sans_ascenseur=FaitExtrait(valeur=True, justification="SANS ascenseur"),
                acces_difficile=INCONNU, zone_abf=INCONNU, depose_integrale=INCONNU, etage=3,
                a_chiffrer_plus_tard=[], questions=[])
    base.update(contexte)
    return ExtractionLLM(lignes=[LigneExtraite(ref=r, quantite=q, justification=f"{q} x {r}") for r, q in lignes], **base)


@pytest.fixture()
def llm():
    faux = FauxChat(extraction())
    app.dependency_overrides[chat_optionnel] = lambda: faux
    yield faux
    app.dependency_overrides.pop(chat_optionnel, None)


@pytest.fixture()
def affaire(client):
    a = client.post("/api/affaires", json={"client_nom": "Pasquier", "titre": "4 fenêtres", "ville": "Caen"}).json()
    client.patch(f"/api/affaires/{a['id']}/contexte", json={"etage": 3, "sans_ascenseur": True})
    n = client.post(f"/api/affaires/{a['id']}/notes", json={"texte": "4 fenêtres pvc 2v, 3e SANS ascenseur", "origine": "saisie"}).json()
    return {**a, "note_id": n["id"]}


def _brouillon(client, affaire, **corps):
    r = client.post(f"/api/affaires/{affaire['id']}/brouillon-devis", json={"notes_ids": [affaire["note_id"]], **corps})
    assert r.status_code == 200, r.text
    return r.json()


def test_brouillon_pasquier_bloque_la_tva_et_pose_la_question(client, affaire, llm):
    b = _brouillon(client, affaire)
    assert b["tva_bloquee"] is True
    assert {q["champ"] for q in b["questions_contexte"]} == {"logement_plus_2ans", "local_pro"}
    assert QUESTION_LOGEMENT in [q["question"] for q in b["questions_contexte"]]
    c = b["chiffrage"]
    assert float(c["total_ht"]) > 0 and c["tva"] == [] and c["total_ttc"] == c["total_ht"]
    assert all(l["code_regle_tva"] == "À CONFIRMER" for l in c["lignes"])
    # 3e étage sans ascenseur -> majoration d'accès du référentiel
    assert b["pre_devis_in"]["majorations_chantier"] == ["MAJ-CHNT-ACCES-08"]
    assert "4 fenêtres pvc 2v" in llm.prompts[0]


def test_reponse_enregistree_et_prioritaire(client, affaire, llm):
    _brouillon(client, affaire, reponses={"logement_plus_2ans": True, "local_pro": False})
    llm.resultat = extraction(logement_plus_2ans=FaitExtrait(valeur=False, justification="neuf"), local_pro=FaitExtrait(valeur=False))
    b = _brouillon(client, affaire)
    assert b["contexte"]["logement_plus_2ans"] is True
    assert client.get(f"/api/affaires/{affaire['id']}").json()["logement_plus_2ans"] is True
    assert b["tva_bloquee"] is False and b["chiffrage"]["tva"]


def test_contexte_lu_dans_la_note_debloque_la_tva(client, affaire, llm):
    llm.resultat = extraction(logement_plus_2ans=FaitExtrait(valeur=True, justification="maison 1978"),
                              local_pro=FaitExtrait(valeur=False, justification="maison"))
    b = _brouillon(client, affaire)
    assert b["tva_bloquee"] is False and b["questions_contexte"] == []
    assert b["contexte"]["logement_plus_2ans"] is True
    assert b["justifications"]["logement_plus_2ans"] == "maison 1978"


def test_montants_viennent_du_moteur(client, affaire, llm):
    b = _brouillon(client, affaire, reponses={"logement_plus_2ans": True, "local_pro": False})
    moteur = client.post("/api/pre-devis/calculer", json=b["pre_devis_in"]).json()
    assert b["chiffrage"]["total_ht"] == moteur["total_ht"] and b["chiffrage"]["total_ttc"] == moteur["total_ttc"]


def test_sources_citent_catalogue_regles_et_notes(client, affaire, llm):
    b = _brouillon(client, affaire, reponses={"logement_plus_2ans": True, "local_pro": False})
    assert f"Note #{affaire['note_id']} (saisie)" in b["sources"]
    assert "Règle MAJ-CHNT-ACCES-08" in b["sources"]
    assert any(s.startswith("Catalogue") for s in b["sources"])


def test_sans_ligne_pas_d_appel_moteur(client, affaire, llm):
    llm.resultat = extraction(lignes=())
    b = _brouillon(client, affaire)
    assert b["chiffrage"] is None and b["pre_devis_in"] is None
    assert b["points_a_verifier"]


def test_llm_en_panne_repli_et_alerte(client, affaire, llm):
    llm.erreur = RuntimeError("quota")
    b = _brouillon(client, affaire)
    assert b["extraction"]["methode"] == "secours"
    assert "Copilote indisponible : extraction simplifiée, vérifiez chaque ligne." in b["alertes"]
    assert [l["ref"] for l in b["extraction"]["lignes"]] == ["PVC-FEN-CONF-04"]


def test_sans_llm_configure_repli(client, affaire):
    app.dependency_overrides[chat_optionnel] = lambda: None
    try:
        assert _brouillon(client, affaire)["extraction"]["methode"] == "secours"
    finally:
        app.dependency_overrides.pop(chat_optionnel, None)


def test_note_d_une_autre_affaire_refusee(client, affaire, llm):
    autre = client.post("/api/affaires", json={"client_nom": "Gaudin", "titre": "Baie"}).json()
    r = client.post(f"/api/affaires/{autre['id']}/brouillon-devis", json={"notes_ids": [affaire["note_id"]]})
    assert r.status_code == 422


def _valider(client, affaire, contexte):
    b = _brouillon(client, affaire, reponses=contexte)
    return client.post(f"/api/affaires/{affaire['id']}/devis", json={
        "pre_devis": b["pre_devis_in"], "notes_ids": [affaire["note_id"]], "objet": "4 fenêtres", "contexte": contexte})


def test_validation_refusee_si_contexte_inconnu(client, affaire, llm):
    b = _brouillon(client, affaire)
    r = client.post(f"/api/affaires/{affaire['id']}/devis", json={
        "pre_devis": b["pre_devis_in"], "notes_ids": [affaire["note_id"]], "objet": "x", "contexte": {}})
    assert r.status_code == 409
    assert r.json()["detail"] == "Contexte TVA incomplet : répondez aux questions avant de valider."


def test_validation_rattache_le_devis_et_avance_la_phase(client, affaire, llm):
    r = _valider(client, affaire, {"logement_plus_2ans": True, "local_pro": False})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["valide_par_bruno"] is True and d["client"] == "Pasquier" and d["ville"] == "Caen"
    assert d["logement_plus_2ans"] is True
    a = client.get(f"/api/affaires/{affaire['id']}").json()
    assert a["phase"] == "devis_envoye" and a["devis_numero"] == d["numero"]
    assert [x["numero"] for x in a["devis"]] == [d["numero"]]


def test_recalcul_reutilise_l_extraction_sans_rappeler_le_llm(client, affaire, llm):
    b = _brouillon(client, affaire)
    assert len(llm.prompts) == 1
    b2 = _brouillon(client, affaire, extraction=b["extraction"], reponses={"logement_plus_2ans": True, "local_pro": False})
    assert len(llm.prompts) == 1  # pas de second appel au modèle
    assert b2["tva_bloquee"] is False and b2["chiffrage"]["tva"]


def test_copilote_desactive_par_parametre(client, affaire, llm):
    r = client.post(f"/api/affaires/{affaire['id']}/brouillon-devis?copilote=false", json={})
    assert r.json()["extraction"]["methode"] == "secours" and llm.prompts == []
    assert r.json()["alertes"] == [] or "Copilote indisponible" not in r.json()["alertes"][0]


def test_aucune_note_cochee_n_utilise_que_le_complement(client, affaire, llm):
    """Bruno décoche toutes les notes et ne garde que son complément : les notes écartées ne sont pas lues."""
    r = client.post(f"/api/affaires/{affaire['id']}/brouillon-devis",
                    json={"notes_ids": [], "complement": "2 fenêtres pvc 2v"})
    assert r.status_code == 200
    assert not any(s.startswith("Note #") for s in r.json()["sources"])
    assert "SANS ascenseur" not in llm.prompts[-1]


# ---------- Modifications de Bruno à la revue ----------
CONTEXTE_OK = {"logement_plus_2ans": True, "local_pro": False}


def test_bruno_modifie_quantite_prix_et_temps_le_moteur_recalcule(client, affaire, llm):
    b = _brouillon(client, affaire, reponses=CONTEXTE_OK)
    catalogue = b["chiffrage"]["lignes"][0]
    e = b["extraction"]
    e["lignes"][0].update(quantite=2, pu_vente_ht="500", temps_pose_h="1.5")
    b2 = _brouillon(client, affaire, extraction=e)
    assert len(llm.prompts) == 1
    l = b2["chiffrage"]["lignes"][0]
    assert l["quantite"] == 2 and float(l["pu_vente_ht"]) == 500 and float(l["total_fourniture_ht"]) == 1000
    assert float(l["temps_pose_unitaire_h"]) == 1.5
    assert float(l["pu_catalogue_ht"]) == float(catalogue["pu_vente_ht"])
    assert float(l["temps_pose_catalogue_h"]) == float(catalogue["temps_pose_unitaire_h"])
    assert l["code_regle_tva"] == catalogue["code_regle_tva"]  # la TVA reste décidée par les règles
    assert "Modifié par Bruno : PVC-FEN-CONF-04" in b2["sources"]
    # la validation chiffre avec les valeurs de Bruno
    r = client.post(f"/api/affaires/{affaire['id']}/devis",
                    json={"pre_devis": b2["pre_devis_in"], "notes_ids": [affaire["note_id"]], "contexte": CONTEXTE_OK})
    assert r.status_code == 201, r.text
    d = client.get(f"/api/devis/{r.json()['numero']}").json()
    assert float(d["lignes"][0]["pu_vente_ht"]) == 500


def test_bruno_ajoute_et_retire_des_lignes(client, affaire, llm):
    b = _brouillon(client, affaire, reponses=CONTEXTE_OK)
    e = b["extraction"]
    e["lignes"] = [{"ref": "KL-BAIE-ALU-02", "quantite": 1, "justification": "Ajouté par Bruno", "manuelle": True}]
    b2 = _brouillon(client, affaire, extraction=e)
    assert [l["ref_produit"] for l in b2["chiffrage"]["lignes"]] == ["KL-BAIE-ALU-02"]
    assert b2["extraction"]["lignes"][0]["manuelle"] is True


def test_prix_saisi_invalide_refuse(client, affaire, llm):
    b = _brouillon(client, affaire)
    e = b["extraction"]
    e["lignes"][0]["pu_vente_ht"] = "-3"
    r = client.post(f"/api/affaires/{affaire['id']}/brouillon-devis", json={"extraction": e})
    assert r.status_code == 422
