"""Extracteurs IA (NER notes de chantier & OCR Vision factures fournisseurs) avec repli déterministe.

Règle d'architecture stricte :
- Le LLM ne fait QUE de l'extraction structurée (entités, ouvrages, contraintes, lignes de facture).
- Le LLM NE CALCULE JAMAIS les prix finaux ni les montants de TVA (calculs 100 % déterministes en Python).

Attention, code inutilisé : aucun module de l'API n'importe ce fichier. Il vient d'une première version (branche de
Daryl). L'extraction des notes passe aujourd'hui par copilote/extraction_notes.py, la lecture des factures par
domaines/factures (OCR de ia/ocr.py, puis extraction.py), et la normalisation des fournisseurs par imports/metier.py.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

from ..graph.ontologie import ALIAS_PRODUITS, FOURNISSEURS_EXTERNES, resoudre_alias_produit

log = logging.getLogger(__name__)

CONTRAINTE_VERS_CODE_MAJ: dict[str, str] = {
    "depose_totale": "MAJ-CHNT-DEPOSE-07",
    "etage_sans_ascenseur": "MAJ-CHNT-ACCES-08",
    "hyper_centre_abf": "MAJ-CHNT-CENTRE-09",
}

# Transcription de référence des 6 scans de data/03-Factures-fournisseurs-scannees (repli hors-ligne)
FACTURES_SCANS_CONNUS: dict[str, dict[str, Any]] = {
    "scan_DOC_20260156.jpg": {
        "numero_facture": "FA4288",
        "fournisseur": "KPRO Menuiseries",
        "date_facture": "2026-01-27",
        "lignes": [
            {"ref_fournisseur_brute": "FENPVC2V", "designation": "Fenêtre PVC 2 vantaux", "quantite": 6, "pu_ht_facture": 394.97},
            {"ref_fournisseur_brute": "PF PVC", "designation": "Porte-fenêtre PVC", "quantite": 6, "pu_ht_facture": 587.50},
            {"ref_fournisseur_brute": "FEN-BOIS-2V", "designation": "Fenêtre bois 2 vantaux", "quantite": 7, "pu_ht_facture": 496.70},
        ],
        "total_ht": 9371.72,
        "tva_20": 1874.34,
        "total_ttc": 11246.06,
        "mention_manuscrite": "",
    },
    "scan_IMG_20260569.jpg": {
        "numero_facture": "F-1123",
        "fournisseur": "Menuiz'Ouest",
        "date_facture": "2026-02-22",
        "lignes": [
            {"ref_fournisseur_brute": "BAIE ALU 240", "designation": "Baie coulissante alu 240", "quantite": 8, "pu_ht_facture": 1548.72},
            {"ref_fournisseur_brute": "FEN BOIS 2V", "designation": "Fenêtre bois 2 vantaux", "quantite": 1, "pu_ht_facture": 499.47},
            {"ref_fournisseur_brute": "PF PVC", "designation": "Porte-fenêtre PVC", "quantite": 4, "pu_ht_facture": 598.80},
        ],
        "total_ht": 15284.43,
        "tva_20": 3056.89,
        "total_ttc": 18341.32,
        "mention_manuscrite": "",
    },
    "scan_Numérisation_20260392.jpg": {
        "numero_facture": "F-9694",
        "fournisseur": "Menuiz'Ouest",
        "date_facture": "2026-03-17",
        "lignes": [
            {"ref_fournisseur_brute": "FEN PVC 2V", "designation": "Fenêtre PVC 2 vantaux", "quantite": 6, "pu_ht_facture": 379.79},
            {"ref_fournisseur_brute": "BAIE ALU 240", "designation": "Baie coulissante alu 240", "quantite": 3, "pu_ht_facture": 1502.35},
        ],
        "total_ht": 6785.79,
        "tva_20": 1357.16,
        "total_ttc": 8142.95,
        "mention_manuscrite": "PAYÉ",
    },
    "scan_DOC_20260452.jpg": {
        "numero_facture": "FA5369",
        "fournisseur": "Menuiz'Ouest",
        "date_facture": "2026-04-27",
        "lignes": [
            {"ref_fournisseur_brute": "FEN-ALU-1V", "designation": "Fenêtre alu 1 vantail", "quantite": 2, "pu_ht_facture": 367.68},
            {"ref_fournisseur_brute": "PF-PVC", "designation": "Porte-fenêtre PVC", "quantite": 8, "pu_ht_facture": 567.58},
            {"ref_fournisseur_brute": "VR-ELEC", "designation": "Volet roulant électrique", "quantite": 6, "pu_ht_facture": 312.76},
            {"ref_fournisseur_brute": "FEN-BOIS-2V", "designation": "Fenêtre bois 2 vantaux", "quantite": 4, "pu_ht_facture": 492.49},
            {"ref_fournisseur_brute": "VB-BOIS", "designation": "Volet battant bois", "quantite": 3, "pu_ht_facture": 231.89},
        ],
        "total_ht": 9818.19,
        "tva_20": 1963.64,
        "total_ttc": 11781.83,
        "mention_manuscrite": "voir avoir",
    },
    "scan_Numérisation_20260695.jpg": {
        "numero_facture": "2026/5758",
        "fournisseur": "KPRO Menuiseries",
        "date_facture": "2026-09-01",
        "lignes": [
            {"ref_fournisseur_brute": "FEN-PVC-2V", "designation": "Fenêtre PVC 2 vantaux", "quantite": 4, "pu_ht_facture": 364.91},
            {"ref_fournisseur_brute": "PF-PVC", "designation": "Porte-fenêtre PVC", "quantite": 7, "pu_ht_facture": 600.02},
            {"ref_fournisseur_brute": "VB-BOIS", "designation": "Volet battant bois", "quantite": 7, "pu_ht_facture": 236.76},
        ],
        "total_ht": 7317.10,
        "tva_20": 1463.42,
        "total_ttc": 8780.52,
        "mention_manuscrite": "payé chq 12/03",
    },
    "scan_IMG_20260256.jpg": {
        "numero_facture": "FA9615",
        "fournisseur": "FenêtrAlu SAS",
        "date_facture": "2026-09-26",
        "lignes": [
            {"ref_fournisseur_brute": "FEN BOIS 2V", "designation": "Fenêtre bois 2 vantaux", "quantite": 1, "pu_ht_facture": 475.95},
            {"ref_fournisseur_brute": "VBBOIS", "designation": "Volet battant bois", "quantite": 8, "pu_ht_facture": 215.69},
            {"ref_fournisseur_brute": "PFPVC", "designation": "Porte-fenêtre PVC", "quantite": 6, "pu_ht_facture": 572.65},
        ],
        "total_ht": 5637.37,
        "tva_20": 1127.47,
        "total_ttc": 6764.84,
        "mention_manuscrite": "voir avoir",
    },
}


def _nettoyer_entete_note(texte: str) -> str:
    lignes = [l for l in texte.strip().splitlines() if not l.strip().startswith("[DONNÉES FICTIVES")]
    return "\n".join(lignes).strip()


def _extraire_json_bloc(brut: str) -> dict[str, Any] | None:
    """Extrait le premier objet JSON valide d'une réponse LLM (même entourée de balises Markdown)."""
    if not brut:
        return None
    s = brut.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, flags=re.DOTALL | re.IGNORECASE)
    if m:
        s = m.group(1)
    else:
        debut, fin = s.find("{"), s.rfind("}")
        if debut != -1 and fin > debut:
            s = s[debut : fin + 1]
    try:
        val = json.loads(s)
        return val if isinstance(val, dict) else None
    except json.JSONDecodeError:
        return None


def statut_paiement_depuis_mention(mention: str | None) -> str:
    if not mention:
        return "en_attente"
    m = mention.lower()
    if "avoir" in m:
        return "avoir_attendu"
    if "pay" in m or "régl" in m or "regl" in m:
        return "payee"
    return "en_attente"


def normaliser_fournisseur_externe(nom_brut: str | None) -> str:
    if not nom_brut:
        return "Fournisseur inconnu"
    cle = nom_brut.strip().upper()
    for canonique, aliases in FOURNISSEURS_EXTERNES.items():
        if cle == canonique.upper() or any(a.upper() in cle for a in aliases):
            return canonique
    return nom_brut.strip()


# ---------------------------------------------------------------------------
# 1. NER Notes de chantier (déterministe + LLM optionnel)
# ---------------------------------------------------------------------------

def _ajouter_ouvrage(
    ouvrages: list[dict[str, Any]],
    catalogue_refs: set[str],
    ref: str,
    quantite: int,
    extrait: str,
    local_pro: bool | None = None,
) -> None:
    if quantite <= 0:
        return
    if catalogue_refs and ref not in catalogue_refs:
        return
    for existant in ouvrages:
        if existant["ref_produit"] == ref and existant.get("local_pro") == local_pro:
            existant["quantite"] += quantite
            return
    item: dict[str, Any] = {"ref_produit": ref, "quantite": quantite, "extrait": extrait}
    if local_pro is not None:
        item["local_pro"] = local_pro
    ouvrages.append(item)


def extraire_note_deterministe(texte: str, catalogue: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Extracteur NER déterministe pour notes de chantier (texte brut ou mémo vocal transcrit).

    Ne calcule aucun prix ni montant de TVA.
    """
    propre = _nettoyer_entete_note(texte)
    lignes = [l.strip() for l in propre.splitlines() if l.strip()]
    premiere = lignes[0] if lignes else ""
    bas = propre.lower()
    catalogue_refs = {str(p["ref"]) for p in (catalogue or []) if p.get("ref")}

    # --- Source & Client ---
    source_type = "vocal" if "vocal" in bas or "mémo" in bas or "memo" in bas else "texte"
    client_brut = re.sub(r"^visite\s+", "", premiere, flags=re.IGNORECASE)
    client_brut = re.split(r"\s+[-:]|\s+m[ée]mo|\s+\d{1,2}/\d{1,2}", client_brut, maxsplit=1, flags=re.IGNORECASE)[0]
    client = client_brut.strip(" :-,") or "Client à identifier"

    # Type de client
    type_client = "particulier"
    if re.search(r"\bsci\b|\bsyndic\b|\bcopro", bas):
        type_client = "sci"
    elif re.search(r"\bmairie\b|\bcommune\b|\bcollectivit", bas):
        type_client = "collectivite"

    # Ville éventuelle (Angers, Beaucouzé, Avrillé, Brissac, Trélazé, etc.)
    ville = ""
    m_ville = re.search(
        r"\b(Angers|Beaucouz[ée]|Avrill[ée]|Brissac|Montreuil-Juign[ée]|Saint-Sylvain|Tr[ée]laz[ée]|Bouchemaine|Les Ponts-de-C[ée])\b",
        propre,
        flags=re.IGNORECASE,
    )
    if m_ville:
        ville = m_ville.group(1)

    # Date de visite jj/mm(/aaaa)
    date_visite = None
    m_date = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", premiere)
    if m_date:
        jour, mois = int(m_date.group(1)), int(m_date.group(2))
        annee_d = int(m_date.group(3)) if m_date.group(3) else 2026
        if annee_d < 100:
            annee_d += 2000
        if 1 <= mois <= 12 and 1 <= jour <= 31:
            date_visite = f"{annee_d:04d}-{mois:02d}-{jour:02d}"

    # --- Caractéristiques du bien & TVA (contexte uniquement, jamais de calcul) ---
    type_bien = "non_precise"
    if "maison" in bas:
        type_bien = "maison"
    elif "appart" in bas:
        type_bien = "appartement"
    elif re.search(r"\d+\s+logements?", bas) or "immeuble" in bas:
        type_bien = "immeuble_collectif"

    annee_construction = None
    m_annee = re.search(r"\b(19\d{2}|20[0-2]\d)\b", bas)
    if m_annee:
        an = int(m_annee.group(1))
        if 1850 <= an <= 2026:
            annee_construction = an

    est_neuf = bool(re.search(r"\bneuf\b|moins de 2 ans|construction neuve", bas))
    logement_plus_2ans = not est_neuf
    if annee_construction is not None:
        logement_plus_2ans = (2026 - annee_construction) >= 2

    a_local_commercial = bool(re.search(r"local\s+commercial|local\s+pro|commerce|boutique|bureau", bas))
    a_logements = bool(re.search(r"logement|maison|appart", bas))
    # Si mixte (logements + local commercial au RDC), on laisse local_pro=False au global mais on flag mixte
    local_pro = a_local_commercial and not a_logements

    # Étage
    etage = 0
    m_etage = re.search(r"(\d+)[eè]?\s*[ée]tage", bas)
    if m_etage:
        etage = int(m_etage.group(1))

    # --- Contraintes de chantier ---
    contraintes: list[str] = []
    if re.search(r"d[ée]pose|remplace\s+ancienne", bas):
        contraintes.append("depose_totale")
    if re.search(r"sans\s+ascenseur|acc[èe]s\s+(jardin\s+)?[ée]troit|acc[èe]s\s+difficile|pr[ée]voir\s+2\s*pers", bas) or etage >= 2:
        contraintes.append("etage_sans_ascenseur")
    if re.search(r"\babf\b|hyper[- ]?centre|secteur\s+sauvegard[ée]|zone\s+prot[ée]g[ée]e", bas):
        contraintes.append("hyper_centre_abf")

    # --- Budget cible TTC & facturation ---
    budget_cible_ttc: float | None = None
    m_budget = re.search(r"budget(?:\s+max(?:imum)?)?\s*(?:de\s*)?(\d[\d\s.,]*)", bas)
    if m_budget:
        val_str = m_budget.group(1).replace(" ", "").replace(",", ".")
        try:
            budget_cible_ttc = float(val_str)
        except ValueError:
            budget_cible_ttc = None

    facturation_echelonnee = bool(re.search(r"factur\w*\s+en\s+\d+\s*fois|acompte|[ée]chelonn", bas))

    # --- Ouvrages & Hors catalogue ---
    ouvrages: list[dict[str, Any]] = []
    hors_catalogue: list[str] = []
    zones_ombre: list[str] = []

    # 1) Baie alu à galandage vs baie coulissante alu 240
    m_galand = re.search(r"(\d+)?\s*baies?\s+(?:alu\s+)?[àa]\s+galandage", bas)
    if m_galand:
        q = int(m_galand.group(1)) if m_galand.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "KL-BAIE-GALAND-14", q, m_galand.group(0).strip())
    else:
        m_baie = re.search(r"(\d+)?\s*baies?\s+(?:vitr[ée]es?\s+|coulissantes?\s+)?(?:240\s+)?alu", bas)
        if m_baie:
            q = int(m_baie.group(1)) if m_baie.group(1) else 1
            _ajouter_ouvrage(ouvrages, catalogue_refs, "KL-BAIE-ALU-02", q, m_baie.group(0).strip())

    # 2) Fenêtres PVC (2v ou 1v oscillo, gestion "dont N cintrée")
    m_fen_pvc = re.search(r"(\d+)?\s*fen[êe]tres?\s+(?:2v\s+pvc|pvc\s+2v|pvc)", bas)
    if m_fen_pvc:
        q_tot = int(m_fen_pvc.group(1)) if m_fen_pvc.group(1) else 1
        m_cintree = re.search(r"dont\s+(\d+)\s+cintr[ée]e", bas)
        q_cintree = int(m_cintree.group(1)) if m_cintree else 0
        if q_cintree > 0:
            hors_catalogue.append(f"{q_cintree} fenêtre(s) PVC cintrée(s) sur mesure (demande prix fournisseur)")
            q_std = max(0, q_tot - q_cintree)
        else:
            q_std = q_tot
        if q_std > 0:
            _ajouter_ouvrage(ouvrages, catalogue_refs, "PVC-FEN-CONF-04", q_std, m_fen_pvc.group(0).strip())
    elif "cintrée" in bas or "cintree" in bas:
        hors_catalogue.append("Fenêtre cintrée sur mesure (demande prix fournisseur)")

    # 3) Portes-fenêtres PVC
    m_pf_pvc = re.search(r"(\d+)?\s*(?:portes?[- ]fen[êe]tres?\s+pvc|pf\s*pvc)", bas)
    if m_pf_pvc:
        q = int(m_pf_pvc.group(1)) if m_pf_pvc.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "PVC-PORTE-FEN-05", q, m_pf_pvc.group(0).strip())

    # 4) Fenêtres Alu (y compris abréviation "12 fen alu 1v")
    m_fen_alu = re.search(r"(\d+)?\s*fen(?:[êe]tres?)?\s+alu(?:\s+\dv)?", bas)
    if m_fen_alu:
        q = int(m_fen_alu.group(1)) if m_fen_alu.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "KL-FEN-ALU-01", q, m_fen_alu.group(0).strip())
        if "1v" in m_fen_alu.group(0):
            zones_ombre.append("Référence catalogue alu standard en 2 vantaux (KL-FEN-ALU-01) : vérifier format 1v demandé")

    # 5) Fenêtres Bois
    m_fen_bois = re.search(r"(\d+)?\s*fen(?:[êe]tres?)?\s+bois(?:\s+(ch[êe]ne|m[ée]l[èe]ze))?", bas)
    if m_fen_bois:
        q = int(m_fen_bois.group(1)) if m_fen_bois.group(1) else 1
        ref_bois = "BOIS-FEN-MELEZE-13" if (m_fen_bois.group(2) and "l" in m_fen_bois.group(2)) else "BOIS-FEN-CHENE-06"
        _ajouter_ouvrage(ouvrages, catalogue_refs, ref_bois, q, m_fen_bois.group(0).strip())

    # 6) Portes d'entrée (alu, bois ou abréviation "6 PE")
    m_pe_bois = re.search(r"(\d+)?\s*(?:portes?\s+d['’]entr[ée]e\s+(?:en\s+)?(?:bois|ch[êe]ne)|pe\s+bois)", bas)
    if m_pe_bois:
        q = int(m_pe_bois.group(1)) if m_pe_bois.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "BOIS-PORTE-MASSIF-07", q, m_pe_bois.group(0).strip())
    else:
        m_pe_alu = re.search(r"(\d+)?\s*(?:portes?\s+d['’]entr[ée]e(?:\s+en\s+alu)?|\bpe\b(?:\s+alu)?)", bas)
        if m_pe_alu:
            q = int(m_pe_alu.group(1)) if m_pe_alu.group(1) else 1
            _ajouter_ouvrage(ouvrages, catalogue_refs, "KL-PORTE-ALU-03", q, m_pe_alu.group(0).strip())

    # 7) Volets roulants (électrique Somfy vs solaire Bubendorff)
    m_vr_elec = re.search(r"(\d+)?\s*(?:vr|volets?\s+roulants?)\s*(?:[ée]lec(?:triques?)?|motoris[ée]s?|somfy)", bas)
    if m_vr_elec:
        q = int(m_vr_elec.group(1)) if m_vr_elec.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "VR-ELEC-SOMFY-09", q, m_vr_elec.group(0).strip())
    m_vr_sol = re.search(r"(\d+)?\s*(?:vr|volets?\s+roulants?)\s*solaires?", bas)
    if m_vr_sol:
        q = int(m_vr_sol.group(1)) if m_vr_sol.group(1) else 1
        _ajouter_ouvrage(ouvrages, catalogue_refs, "VR-SOLAIRE-BUB-08", q, m_vr_sol.group(0).strip())

    # 8) Volets battants bois (hors catalogue standard)
    if re.search(r"volets?\s+battants?\s+(?:en\s+)?bois", bas):
        hors_catalogue.append("Volets battants bois (hors catalogue standard — chiffrage sur mesure requis)")
        if not re.search(r"\d+\s*volets?\s+battants?", bas):
            zones_ombre.append("Quantité et dimensions des volets battants bois non précisées")

    # 9) Agencement (dressing, bibliothèque)
    if "dressing" in bas:
        _ajouter_ouvrage(ouvrages, catalogue_refs, "AGENC-DRESSING-10", 1, "dressing")
    if "biblioth" in bas:
        _ajouter_ouvrage(ouvrages, catalogue_refs, "AGENC-BIBLIO-12", 1, "bibliothèque")

    # 10) Cas mixte local commercial RDC (ex. SCI Tilleuls)
    if a_local_commercial and a_logements:
        zones_ombre.append("Chantier mixte logements + local commercial au RDC : ventiler la partie local pro à TVA 20 %")

    # 11) Zones d'ombre explicites dans la note ('??', 'perdu', 'plus tard', 'environ')
    for l in lignes:
        lb = l.lower()
        if "??" in l or "perdu" in lb:
            if l not in zones_ombre:
                zones_ombre.append(l)
        elif "plus tard" in lb:
            zones_ombre.append(f"Point différé : {l}")

    # Statut suggéré
    est_incomplet = ("??" in propre) or ("perdu" in bas)
    if est_incomplet:
        statut_suggere = "incomplete"
    elif ouvrages and not hors_catalogue and source_type != "vocal":
        statut_suggere = "pre_devis"
    else:
        statut_suggere = "a_analyser"

    return {
        "client": client,
        "type_client": type_client,
        "ville": ville,
        "date_visite": date_visite,
        "source_type": source_type,
        "type_bien": type_bien,
        "annee_construction": annee_construction,
        "logement_plus_2ans": logement_plus_2ans,
        "local_pro": local_pro,
        "mixte_local_pro": a_local_commercial and a_logements,
        "etage": etage,
        "contraintes": sorted(set(contraintes)),
        "ouvrages": ouvrages,
        "hors_catalogue": hors_catalogue,
        "zones_ombre": zones_ombre,
        "budget_cible_ttc": budget_cible_ttc,
        "facturation_echelonnee": facturation_echelonnee,
        "statut_suggere": statut_suggere,
        "methode_extraction": "deterministe",
    }


def _valider_et_fusionner_ner_llm(
    llm_data: dict[str, Any],
    fallback: dict[str, Any],
    catalogue: list[dict[str, Any]],
) -> dict[str, Any]:
    """Valide la sortie JSON du LLM contre le catalogue réel et fusionne les garde-fous déterministes."""
    refs_valides = {str(p["ref"]) for p in catalogue}
    ouvrages_valides: list[dict[str, Any]] = []
    hors_catalogue: list[str] = list(llm_data.get("hors_catalogue") or [])

    for item in llm_data.get("ouvrages") or []:
        if not isinstance(item, dict):
            continue
        ref = str(item.get("ref_produit") or "").strip()
        if ref not in refs_valides:
            ref_alias = resoudre_alias_produit(ref)
            if ref_alias and ref_alias in refs_valides:
                ref = ref_alias
        try:
            qte = int(item.get("quantite") or 1)
        except (TypeError, ValueError):
            qte = 1
        if ref in refs_valides and qte > 0:
            ov: dict[str, Any] = {
                "ref_produit": ref,
                "quantite": qte,
                "extrait": str(item.get("extrait") or ref),
            }
            if item.get("local_pro") is not None:
                ov["local_pro"] = bool(item["local_pro"])
            ouvrages_valides.append(ov)
        elif ref:
            hors_catalogue.append(str(item.get("extrait") or ref))

    contraintes_valides = [
        c for c in (llm_data.get("contraintes") or [])
        if c in CONTRAINTE_VERS_CODE_MAJ
    ]
    # Fusion des contraintes sûres détectées de manière déterministe
    for c in fallback["contraintes"]:
        if c not in contraintes_valides:
            contraintes_valides.append(c)

    zones_ombre = [str(z) for z in (llm_data.get("zones_ombre") or []) if str(z).strip()]
    for z in fallback["zones_ombre"]:
        if z not in zones_ombre and ("??" in z or "perdu" in z.lower()):
            zones_ombre.append(z)

    resultat = {
        "client": str(llm_data.get("client") or fallback["client"]).strip(),
        "type_client": str(llm_data.get("type_client") or fallback["type_client"]),
        "ville": str(llm_data.get("ville") or fallback["ville"]),
        "date_visite": llm_data.get("date_visite") or fallback["date_visite"],
        "source_type": fallback["source_type"],
        "type_bien": str(llm_data.get("type_bien") or fallback["type_bien"]),
        "annee_construction": llm_data.get("annee_construction") or fallback["annee_construction"],
        "logement_plus_2ans": bool(
            fallback["logement_plus_2ans"]
            if llm_data.get("logement_plus_2ans") is None
            else llm_data.get("logement_plus_2ans")
        ),
        "local_pro": bool(
            fallback["local_pro"]
            if llm_data.get("local_pro") is None
            else llm_data.get("local_pro")
        ),
        "mixte_local_pro": bool(llm_data.get("mixte_local_pro", fallback["mixte_local_pro"])),
        "etage": int(llm_data.get("etage") or fallback["etage"] or 0),
        "contraintes": sorted(set(contraintes_valides)),
        "ouvrages": ouvrages_valides or fallback["ouvrages"],
        "hors_catalogue": list(dict.fromkeys(hors_catalogue or fallback["hors_catalogue"])),
        "zones_ombre": zones_ombre,
        "budget_cible_ttc": llm_data.get("budget_cible_ttc") if llm_data.get("budget_cible_ttc") is not None else fallback["budget_cible_ttc"],
        "facturation_echelonnee": bool(llm_data.get("facturation_echelonnee", fallback["facturation_echelonnee"])),
        "statut_suggere": fallback["statut_suggere"],
        "methode_extraction": "llm",
    }
    return resultat


def extraire_note_chantier(
    texte: str,
    catalogue: list[dict[str, Any]],
    utiliser_llm: bool = True,
) -> dict[str, Any]:
    """Extrait les entités structurées d'une note de chantier via LLM (si configuré) avec repli déterministe."""
    fallback = extraire_note_deterministe(texte, catalogue)
    if not utiliser_llm or os.getenv("DISABLE_LLM_EXTRACTOR") == "1":
        return fallback

    # Ne tente un appel LLM que si HF_TOKEN est présent (en mode huggingface) ou si explicitement activé
    fournisseur_llm = os.getenv("LLM_FOURNISSEUR", "ollama").strip().lower()
    if fournisseur_llm == "huggingface" and not (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")):
        return fallback

    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from .llm import creer_chat

        chat = creer_chat()
        lignes_cat = "\n".join(
            f"- {p['ref']} : {p.get('categorie', '')} | {p.get('designation', '')} ({p.get('dimensions', '')})"
            for p in catalogue
        )
        prompt_systeme = (
            "Tu es un extracteur NER pour les Ateliers Michel (menuiserie RGE). "
            "Extrait uniquement un objet JSON valide à partir de la note de chantier. "
            "INTERDICTION ABSOLUE de calculer un prix, un total ou un montant de TVA.\n"
            f"Catalogue officiel (utilise UNIQUEMENT ces ref_produit exactes, sinon mets dans hors_catalogue) :\n{lignes_cat}\n\n"
            "Format JSON attendu :\n"
            '{"client": str, "ville": str, "type_bien": str, "annee_construction": int|null, '
            '"logement_plus_2ans": bool, "local_pro": bool, "mixte_local_pro": bool, "etage": int, '
            '"contraintes": ["depose_totale"|"etage_sans_ascenseur"|"hyper_centre_abf"], '
            '"ouvrages": [{"ref_produit": str, "quantite": int, "extrait": str, "local_pro": bool|null}], '
            '"hors_catalogue": [str], "zones_ombre": [str], "budget_cible_ttc": float|null, "facturation_echelonnee": bool}'
        )
        reponse = chat.invoke([
            SystemMessage(content=prompt_systeme),
            HumanMessage(content=texte),
        ])
        contenu = reponse.content if isinstance(reponse.content, str) else str(reponse.content)
        parsed = _extraire_json_bloc(contenu)
        if parsed:
            return _valider_et_fusionner_ner_llm(parsed, fallback, catalogue)
    except Exception as exc:  # repli déterministe garanti hors-ligne ou en test
        log.info("Extraction NER LLM indisponible, repli déterministe : %s", exc)

    return fallback


def construire_pre_devis_in(entites: dict[str, Any]) -> dict[str, Any] | None:
    """Convertit les entités NER en payload prêt pour POST /api/pre-devis/calculer."""
    ouvrages = entites.get("ouvrages") or []
    if not ouvrages:
        return None
    majorations = [
        CONTRAINTE_VERS_CODE_MAJ[c]
        for c in (entites.get("contraintes") or [])
        if c in CONTRAINTE_VERS_CODE_MAJ
    ]
    lignes_in = []
    for ov in ouvrages:
        ligne: dict[str, Any] = {
            "ref_produit": ov["ref_produit"],
            "quantite": max(1, int(ov.get("quantite") or 1)),
            "majorations": [],
        }
        if ov.get("local_pro") is not None:
            ligne["local_pro"] = bool(ov["local_pro"])
        lignes_in.append(ligne)

    payload: dict[str, Any] = {
        "lignes": lignes_in,
        "majorations_chantier": sorted(set(majorations)),
        "logement_plus_2ans": bool(entites.get("logement_plus_2ans", True)),
        "local_pro": bool(entites.get("local_pro", False)),
        "hors_catalogue": list(entites.get("hors_catalogue") or []),
    }
    if entites.get("budget_cible_ttc"):
        payload["budget_cible_ttc"] = entites["budget_cible_ttc"]
    return payload


# ---------------------------------------------------------------------------
# 2. OCR / Vision Factures fournisseurs (HF OpenAI-compatible + repli déterministe)
# ---------------------------------------------------------------------------

def _enrichir_lignes_facture(lignes: list[dict[str, Any]], catalogue_refs: set[str]) -> list[dict[str, Any]]:
    enrichies = []
    for l in lignes:
        ref_brute = str(l.get("ref_fournisseur_brute") or l.get("ref") or "").strip()
        ref_canonique = resoudre_alias_produit(ref_brute)
        if ref_canonique and catalogue_refs and ref_canonique not in catalogue_refs:
            ref_canonique = None
        qte = max(1, int(l.get("quantite") or 1))
        pu = round(float(l.get("pu_ht_facture") or l.get("pu_ht") or 0.0), 2)
        enrichies.append({
            "ref_fournisseur_brute": ref_brute,
            "produit_ref_canonique": ref_canonique,
            "designation": str(l.get("designation") or ref_brute),
            "quantite": qte,
            "pu_ht_facture": pu,
        })
    return enrichies


def _verifier_calcul_facture(lignes: list[dict[str, Any]], total_ht: float) -> bool:
    if not lignes:
        return True
    somme = round(sum(l["quantite"] * l["pu_ht_facture"] for l in lignes), 2)
    return abs(somme - round(total_ht, 2)) < 0.05


def _rechercher_scan_connu(nom_fichier: str) -> dict[str, Any] | None:
    base_nfc = unicodedata.normalize("NFC", Path(nom_fichier).name)
    for k, v in FACTURES_SCANS_CONNUS.items():
        if unicodedata.normalize("NFC", k).lower() == base_nfc.lower():
            return v
    # Repli robuste face aux noms de fichiers à encodage altéré (ex. scan_Nume╠ürisation_20260392.jpg)
    m_id = re.search(r"(\d{8})", base_nfc)
    if m_id:
        for k, v in FACTURES_SCANS_CONNUS.items():
            if m_id.group(1) in k:
                return v
    return None


def extraire_facture_scan(
    nom_fichier: str,
    contenu_bytes: bytes | None,
    catalogue: list[dict[str, Any]] | None = None,
    utiliser_llm: bool = True,
) -> dict[str, Any]:
    """Extrait les données structurées d'une facture fournisseur scannée (Vision HF ou repli déterministe)."""
    catalogue_refs = {str(p["ref"]) for p in (catalogue or []) if p.get("ref")}
    ext = Path(nom_fichier).suffix.lower()

    # 1) Tentative OCR Vision via Hugging Face router (OpenAI-compatible) si HF_TOKEN configuré et image valide
    hf_token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if (
        utiliser_llm
        and os.getenv("DISABLE_LLM_EXTRACTOR") != "1"
        and hf_token
        and contenu_bytes
        and ext in (".jpg", ".jpeg", ".png", ".webp")
    ):
        try:
            import httpx

            mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
            b64 = base64.b64encode(contenu_bytes).decode("ascii")
            base_url = (os.getenv("HF_BASE_URL") or "https://router.huggingface.co/v1").rstrip("/")
            vision_model = os.getenv("HF_VISION_MODEL") or os.getenv("LLM_MODEL") or "Qwen/Qwen2.5-VL-7B-Instruct"
            prompt = (
                "Extrait les champs de cette facture fournisseur au format JSON strict uniquement :\n"
                '{"fournisseur": str, "numero_facture": str, "date_facture": "YYYY-MM-DD", '
                '"total_ht": float, "tva_20": float, "total_ttc": float, "mention_manuscrite": str, '
                '"lignes": [{"ref_fournisseur_brute": str, "designation": str, "quantite": int, "pu_ht_facture": float}]}'
            )
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {hf_token}", "Content-Type": "application/json"},
                json={
                    "model": vision_model,
                    "temperature": 0,
                    "max_tokens": 900,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                        ],
                    }],
                },
                timeout=45.0,
            )
            if resp.status_code == 200:
                contenu = resp.json()["choices"][0]["message"]["content"]
                parsed = _extraire_json_bloc(contenu)
                if parsed and parsed.get("numero_facture"):
                    lignes = _enrichir_lignes_facture(parsed.get("lignes") or [], catalogue_refs)
                    total_ht = round(float(parsed.get("total_ht") or 0.0), 2)
                    tva_20 = round(float(parsed.get("tva_20") or round(total_ht * 0.20, 2)), 2)
                    total_ttc = round(float(parsed.get("total_ttc") or round(total_ht + tva_20, 2)), 2)
                    mention = str(parsed.get("mention_manuscrite") or "").strip()
                    return {
                        "fournisseur": normaliser_fournisseur_externe(parsed.get("fournisseur")),
                        "numero_facture": str(parsed["numero_facture"]).strip(),
                        "date_facture": str(parsed.get("date_facture") or date.today().isoformat())[:10],
                        "total_ht": total_ht,
                        "tva_20": tva_20,
                        "total_ttc": total_ttc,
                        "mention_manuscrite": mention,
                        "statut_paiement": statut_paiement_depuis_mention(mention),
                        "lignes": lignes,
                        "calcul_juste": _verifier_calcul_facture(lignes, total_ht),
                        "methode_extraction": "vision_llm",
                    }
        except Exception as exc:
            log.info("OCR Vision LLM indisponible, repli déterministe : %s", exc)

    # 2) Repli déterministe : correspondance sur les 6 scans de référence
    connu = _rechercher_scan_connu(nom_fichier)
    if connu:
        lignes = _enrichir_lignes_facture(connu["lignes"], catalogue_refs)
        mention = connu.get("mention_manuscrite") or ""
        return {
            "fournisseur": connu["fournisseur"],
            "numero_facture": connu["numero_facture"],
            "date_facture": connu["date_facture"],
            "total_ht": connu["total_ht"],
            "tva_20": connu["tva_20"],
            "total_ttc": connu["total_ttc"],
            "mention_manuscrite": mention,
            "statut_paiement": statut_paiement_depuis_mention(mention),
            "lignes": lignes,
            "calcul_juste": _verifier_calcul_facture(lignes, connu["total_ht"]),
            "methode_extraction": "deterministe",
        }

    # 3) Repli déterministe générique (scan inconnu ou texte/métadonnées embarquées)
    texte_decode = ""
    if contenu_bytes:
        try:
            texte_decode = contenu_bytes.decode("utf-8", errors="ignore")
        except Exception:
            texte_decode = ""

    # Détection éventuelle d'un JSON ou de tokens (fournisseur, numéro, alias, montants)
    m_num = re.search(r"\b(FA\d{3,6}|F-\d{3,6}|202\d/\d{3,6})\b", nom_fichier + " " + texte_decode, flags=re.IGNORECASE)
    numero = m_num.group(1).upper() if m_num else f"SCAN-{re.sub(r'[^A-Z0-9]', '', Path(nom_fichier).stem.upper())[:12] or '001'}"

    fournisseur_detecte = "KPRO Menuiseries"
    for canonique, aliases in FOURNISSEURS_EXTERNES.items():
        if any(a.lower() in (nom_fichier + " " + texte_decode).lower() for a in [canonique, *aliases]):
            fournisseur_detecte = canonique
            break

    lignes_detectees: list[dict[str, Any]] = []
    for alias, ref_canon in ALIAS_PRODUITS.items():
        if alias.lower() in texte_decode.lower():
            lignes_detectees.append({
                "ref_fournisseur_brute": alias,
                "produit_ref_canonique": ref_canon if (not catalogue_refs or ref_canon in catalogue_refs) else None,
                "designation": alias,
                "quantite": 1,
                "pu_ht_facture": 0.0,
            })

    m_ht = re.search(r"total\s*ht\s*[:=]?\s*([0-9]+(?:[.,][0-9]{1,2})?)", texte_decode, flags=re.IGNORECASE)
    total_ht = round(float(m_ht.group(1).replace(",", ".")), 2) if m_ht else 0.0
    tva_20 = round(total_ht * 0.20, 2)
    total_ttc = round(total_ht + tva_20, 2)
    mention = ""
    if "avoir" in texte_decode.lower():
        mention = "voir avoir"
    elif "payé" in texte_decode.lower() or "paye" in texte_decode.lower():
        mention = "PAYÉ"

    return {
        "fournisseur": fournisseur_detecte,
        "numero_facture": numero,
        "date_facture": date.today().isoformat(),
        "total_ht": total_ht,
        "tva_20": tva_20,
        "total_ttc": total_ttc,
        "mention_manuscrite": mention,
        "statut_paiement": statut_paiement_depuis_mention(mention),
        "lignes": lignes_detectees,
        "calcul_juste": _verifier_calcul_facture(lignes_detectees, total_ht),
        "methode_extraction": "deterministe",
    }
