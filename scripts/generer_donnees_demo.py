"""Génère frontend/src/data/demo.json à partir des fichiers bruts de /data.

Ces données alimentent les blocs du front que l'API ne couvre pas encore
(suivi des devis, notes, comptabilité, factures, alertes CRM et planning).
Rien n'est inventé : chaque valeur est lue dans un fichier ou calculée.
Les choix d'interprétation sont listés dans REGLES et recopiés dans le JSON.

Lancer depuis la racine du dépôt :  python scripts/generer_donnees_demo.py
Dépendance : openpyxl (déjà requise par le backend).
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
SORTIE = RACINE / "frontend" / "src" / "data" / "demo.json"

AUJOURDHUI = date(2026, 12, 15)  # date de référence de la démo
SEUIL_SANS_REPONSE_J = 15  # CDCF module 1 : relance après N jours

REGLES = [
    "Statuts normalisés : « ok » / « SIGNE » = signé, vide = en attente, « à refaire » = brouillon, « perdu » = refusé.",
    "Anciens devis PDF absents du suivi : sans statut, donc « en attente ».",
    "Dates « jj/mm » sans année : année 2026.",
    "Montants du suivi : saisis sans préciser HT ou TTC ; traités comme HT.",
    "Relance « x » ou « oui » = 1 relance, « 2 » = 2, « relancé 2x » = 2.",
    "Lignes marquées « DOUBLON » (même n° et même contenu) : retirées, signalées.",
    "Attestation TVA : connue uniquement par les anciens devis PDF ; sinon « non renseignée ».",
    "Note de chantier « incomplète » si elle contient « ?? » ou « perdu ».",
    "Factures scannées : transcrites à la lecture des images (pas d'OCR automatique).",
]


# ---------------------------------------------------------------- utilitaires

def nombre(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^0-9,.\-]", "", str(v)).replace(",", ".")
    return float(s) if s else None


def date_suivi(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if not v:
        return None
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", s)
    if m:
        return date(2026, int(m[2]), int(m[1]))
    return None


def statut_suivi(v) -> tuple[str, int | None]:
    s = (v or "").strip().lower()
    if not s:
        return "en_attente", None
    if s.startswith("sign") or s == "ok":
        return "signe", None
    if s.startswith("envoy"):
        return "envoye", None
    if s.startswith("relanc"):
        m = re.search(r"(\d+)", s)
        return "relance", int(m[1]) if m else 1
    if s == "en attente":
        return "en_attente", None
    if "refaire" in s:
        return "brouillon", None
    if s == "perdu":
        return "refuse", None
    raise ValueError(f"Statut inconnu : {v!r}")


def relances(v) -> int:
    s = str(v or "").strip().lower()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    return 1  # « x », « oui »


def tva_suivi(v) -> float | None:
    s = str(v or "").replace(",", ".")
    for t in (5.5, 10.0, 20.0):
        if re.match(rf"^{t:g}\b", s.strip()):
            return t
    return None


def nom_client(v: str) -> str:
    s = v.strip()
    if s.isupper():  # « MME PASQUIER » -> « Mme Pasquier »
        s = " ".join(w.capitalize() if w not in ("M.",) else w for w in s.split())
        s = s.replace("Mme ", "Mme ").replace("Bertrand-lemoine", "Bertrand-Lemoine")
    return s


def numero_canonique(v: str) -> str:
    s = str(v).strip()
    if m := re.fullmatch(r"D(\d+)", s):
        return f"D2026-{int(m[1]):03d}"
    if m := re.fullmatch(r"2026/(\d+)", s):
        return f"D2026-{int(m[1]):03d}"
    return s


# ---------------------------------------------------------------- suivi devis

def lire_suivi():
    ws = load_workbook(DATA / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx", data_only=True).worksheets[0]
    lignes = [r for r in ws.iter_rows(min_row=3, values_only=True) if r[0]]
    devis, doublons, vus = [], [], {}
    for brut in lignes:
        num, d, client, ville, objet, montant, tva, statut, relance, remarque = brut
        cle = (str(num), str(d), client, objet, str(montant))
        if (remarque or "").strip().upper() == "DOUBLON" or cle in vus:
            doublons.append(str(num))
            continue
        vus[cle] = True
        st, nb_statut = statut_suivi(statut)
        devis.append({
            "numero": numero_canonique(num),
            "numeroBrut": str(num),
            "date": date_suivi(d).isoformat() if date_suivi(d) else None,
            "client": nom_client(client),
            "ville": ville,
            "objet": objet,
            "montantHt": nombre(montant),
            "tva": tva_suivi(tva),
            "statut": st,
            "relances": nb_statut if nb_statut is not None else relances(relance),
            "attestation": "non_renseignee",
            "remarque": remarque,
            "origine": "suivi",
        })
    return devis, doublons


# Relevés des anciens devis PDF (data/04-Devis-anciens), lus avec pdftotext.
DEVIS_PDF = [
    {"fichier": "devis_Pasquier_3.pdf", "numero": "D2026-099", "client": "Mme Bertrand-Lemoine", "ville": "Beaucouzé",
     "objet": "Volets battants bois ×2, volets roulants élec. ×3, fenêtres alu ×6, portes d'entrée alu ×4",
     "totalHt": 14865.00, "tva": 5.5, "pose": 780, "attestation": "non_fournie"},
    {"fichier": "devis_Pasquier_5.pdf", "numero": "D2026-018", "client": "Mairie de Saint-Sylvain", "ville": "Avrillé",
     "objet": "Portes-fenêtres PVC ×3", "totalHt": 3450.00, "tva": 10.0, "pose": 780, "attestation": "fournie_ou_na"},
    {"fichier": "devis_Saint-Sylvain_4.pdf", "numero": "D98", "client": "M. Le Goff", "ville": "Montreuil-Juigné",
     "objet": "Fenêtres alu ×2, fenêtres bois ×5, volets roulants élec. ×4",
     "totalHt": 7740.00, "tva": 5.5, "pose": 780, "attestation": "non_fournie"},
    {"fichier": "devis_Tilleuls_1.pdf", "numero": "DV90", "client": "Mme Nguyen", "ville": "Brissac",
     "objet": "Fenêtre bois ×1, fenêtres PVC ×6, portes-fenêtres PVC ×3", "totalHt": 8322.00, "tva": 10.0, "pose": 1200,
     "attestation": "fournie_ou_na"},
    {"fichier": "devis_Tilleuls_2.pdf", "numero": "DV31", "client": "M. Rouxel", "ville": "Avrillé",
     "objet": "Porte d'entrée alu, fenêtres bois ×5, baies alu ×4, volets roulants élec. ×3", "totalHt": 17055.00,
     "tva": 10.0, "pose": None, "attestation": "fournie_ou_na"},
]


# ---------------------------------------------------------------- factures

# Transcription des 6 scans (data/03-Factures-fournisseurs-scannees).
FACTURES = [
    {"scan": "scan_DOC_20260156.jpg", "numero": "FA4288", "fournisseur": "KPRO Menuiseries", "date": "2026-01-27",
     "lignes": [("FENPVC2V", "Fenêtre PVC 2 vantaux", 6, 394.97), ("PF PVC", "Porte-fenêtre PVC", 6, 587.50),
                ("FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 7, 496.70)],
     "totalHt": 9371.72, "tva": 1874.34, "totalTtc": 11246.06, "mention": None},
    {"scan": "scan_IMG_20260569.jpg", "numero": "F-1123", "fournisseur": "Menuiz'Ouest", "date": "2026-02-22",
     "lignes": [("BAIE ALU 240", "Baie coulissante alu 240", 8, 1548.72), ("FEN BOIS 2V", "Fenêtre bois 2 vantaux", 1, 499.47),
                ("PF PVC", "Porte-fenêtre PVC", 4, 598.80)],
     "totalHt": 15284.43, "tva": 3056.89, "totalTtc": 18341.32, "mention": None},
    {"scan": "scan_Numérisation_20260392.jpg", "numero": "F-9694", "fournisseur": "Menuiz'Ouest", "date": "2026-03-17",
     "lignes": [("FEN PVC 2V", "Fenêtre PVC 2 vantaux", 6, 379.79), ("BAIE ALU 240", "Baie coulissante alu 240", 3, 1502.35)],
     "totalHt": 6785.79, "tva": 1357.16, "totalTtc": 8142.95, "mention": "PAYÉ"},
    {"scan": "scan_DOC_20260452.jpg", "numero": "FA5369", "fournisseur": "Menuiz'Ouest", "date": "2026-04-27",
     "lignes": [("FEN-ALU-1V", "Fenêtre alu 1 vantail", 2, 367.68), ("PF-PVC", "Porte-fenêtre PVC", 8, 567.58),
                ("VR-ELEC", "Volet roulant électrique", 6, 312.76), ("FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 4, 492.49),
                ("VB-BOIS", "Volet battant bois", 3, 231.89)],
     "totalHt": 9818.19, "tva": 1963.64, "totalTtc": 11781.83, "mention": "voir avoir"},
    {"scan": "scan_Numérisation_20260695.jpg", "numero": "2026/5758", "fournisseur": "KPRO Menuiseries", "date": "2026-09-01",
     "lignes": [("FEN-PVC-2V", "Fenêtre PVC 2 vantaux", 4, 364.91), ("PF-PVC", "Porte-fenêtre PVC", 7, 600.02),
                ("VB-BOIS", "Volet battant bois", 7, 236.76)],
     "totalHt": 7317.10, "tva": 1463.42, "totalTtc": 8780.52, "mention": "payé chq 12/03"},
    {"scan": "scan_IMG_20260256.jpg", "numero": "FA9615", "fournisseur": "FenêtrAlu SAS", "date": "2026-09-26",
     "lignes": [("FEN BOIS 2V", "Fenêtre bois 2 vantaux", 1, 475.95), ("VBBOIS", "Volet battant bois", 8, 215.69),
                ("PFPVC", "Porte-fenêtre PVC", 6, 572.65)],
     "totalHt": 5637.37, "tva": 1127.47, "totalTtc": 6764.84, "mention": "voir avoir"},
]


def lire_tarifs_perso() -> dict[str, float]:
    """Prix d'achat HT de l'onglet « tarifs perso », indexés par désignation."""
    ws = load_workbook(DATA / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx", data_only=True)["tarifs perso"]
    return {r[1]: float(r[2]) for r in ws.iter_rows(min_row=3, values_only=True) if r[0]}


def statut_paiement(mention: str | None) -> str:
    if not mention:
        return "non_indique"
    m = mention.lower()
    if "avoir" in m:
        return "avoir_attendu"
    if "pay" in m:
        return "payee"
    return "non_indique"


# ---------------------------------------------------------------- compta

def lire_compta():
    texte = (DATA / "02-Comptabilite" / "export_compta_2026_cabinet.csv").read_text(encoding="latin-1").splitlines()
    lecteur = csv.DictReader(texte[1:], delimiter=";")
    mois = defaultdict(lambda: {"facture": 0.0, "encaisse": 0.0, "achats": 0.0})
    pieces = set()
    for e in lecteur:
        m = int(e["EcritureDate"][4:6])
        debit, credit = nombre(e["Debit"]) or 0, nombre(e["Credit"]) or 0
        pieces.add(e["PieceRef"].strip())
        if e["JournalCode"] == "VE":
            mois[m]["facture"] += credit
        elif e["JournalCode"] == "BQ":
            mois[m]["encaisse"] += debit
        elif e["JournalCode"] == "AC":
            mois[m]["achats"] += debit
    noms = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
    serie = [{"mois": noms[m - 1], **{k: round(v) for k, v in mois[m].items()}} for m in range(1, 12)]
    return serie, pieces


# ---------------------------------------------------------------- planning

def lire_planning():
    ws = load_workbook(DATA / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx", data_only=True).worksheets[0]
    lignes = [r for r in ws.iter_rows(min_row=3, values_only=True) if r[0]]
    par_ouvrage = defaultdict(lambda: {"poses": 0, "prevues": 0.0, "reelles": 0.0, "sav": 0})
    sans_reel = 0
    for sem, jour, equipe, client, adresse, ouvrage, prev, reel, note in lignes:
        o = par_ouvrage[ouvrage]
        if note == "reprise SAV":
            o["sav"] += 1
        if reel is None:
            sans_reel += 1
            continue
        o["poses"] += 1
        o["prevues"] += prev
        o["reelles"] += reel
    stats = sorted(
        ({"ouvrage": k, **v, "ecartPct": round((v["reelles"] / v["prevues"] - 1) * 100, 1) if v["prevues"] else 0}
         for k, v in par_ouvrage.items()),
        key=lambda s: -s["ecartPct"],
    )
    return stats, len(lignes), sans_reel, Counter(r[8] for r in lignes)


# ---------------------------------------------------------------- notes

def lire_notes():
    notes = []
    for f in sorted((DATA / "05-Notes-de-chantier").glob("note_*.txt")):
        texte = f.read_text(encoding="utf-8").split("\n", 1)[1].strip()
        premiere = texte.splitlines()[0]
        vocal = "vocal" in premiere.lower()
        m = re.search(r"(\d{1,2})/(\d{1,2})", texte)
        manques = []
        if "??" in texte:
            manques += [l.strip() for l in texte.splitlines() if "??" in l]
        if "perdu" in texte:
            manques += [l.strip() for l in texte.splitlines() if "perdu" in l and l.strip() not in manques]
        client = re.split(r"\s+[-:]|\s+mémo|\s+\d", premiere.replace("visite ", ""))[0].strip()
        notes.append({
            "id": f.stem,
            "fichier": f.name,
            "client": client,
            "date": date(2026, int(m[2]), int(m[1])).isoformat() if m else None,
            "source": "vocal" if vocal else "texte",
            "statut": "incomplete" if manques else ("pre_devis" if f.stem == "note_01" else "a_analyser"),
            "extrait": " ".join(texte.splitlines()[1:])[:110] if not vocal else texte.split('"')[1][:110],
            "manques": manques,
        })
    return notes


# ---------------------------------------------------------------- assemblage

def main():
    devis, doublons = lire_suivi()
    tarifs = lire_tarifs_perso()
    compta, pieces_compta = lire_compta()
    planning, nb_poses, sans_reel, notes_planning = lire_planning()
    notes = lire_notes()

    # Anciens devis PDF : ajout ou rapprochement avec le suivi.
    index = {d["numero"]: d for d in devis}
    ecarts_pdf = []
    for p in DEVIS_PDF:
        num = numero_canonique(p["numero"]) if re.fullmatch(r"D\d+", p["numero"]) else p["numero"]
        if num in index:
            s = index[num]
            if s["client"] != p["client"] or abs((s["montantHt"] or 0) - p["totalHt"]) > 1:
                ecarts_pdf.append({"numero": num, "fichier": p["fichier"], "suivi": f"{s['client']} · {s['montantHt']:.0f} €",
                                   "pdf": f"{p['client']} · {p['totalHt']:.0f} € HT"})
        else:
            devis.append({
                "numero": num, "numeroBrut": p["numero"], "date": None, "client": p["client"], "ville": p["ville"],
                "objet": p["objet"], "montantHt": p["totalHt"], "tva": p["tva"], "statut": "en_attente",
                "relances": 0, "attestation": "non_fournie" if p["attestation"] == "non_fournie" else "non_renseignee",
                "remarque": f"Absent du suivi · {p['fichier']}", "origine": "pdf",
            })

    # Pipeline et indicateurs.
    ordre = ["brouillon", "envoye", "en_attente", "relance", "signe", "refuse"]
    pipeline = [{"statut": s, "nombre": sum(1 for d in devis if d["statut"] == s),
                 "montantHt": round(sum(d["montantHt"] or 0 for d in devis if d["statut"] == s))} for s in ordre]
    nb = {p["statut"]: p["nombre"] for p in pipeline}
    seuil = AUJOURDHUI - timedelta(days=SEUIL_SANS_REPONSE_J)
    sans_reponse = sorted(
        (d for d in devis if d["statut"] in ("envoye", "relance") and d["date"] and date.fromisoformat(d["date"]) < seuil),
        key=lambda d: d["date"],
    )
    a_verifier = [d["numero"] for d in devis if (d["remarque"] or "").strip().lower() == "doublon ?"]
    tva_inconnue = [d["numero"] for d in devis if d["tva"] is None]

    # Factures : contrôle arithmétique, écart au tarif perso, présence dans la compta.
    factures = []
    for f in FACTURES:
        somme = round(sum(q * pu for _, _, q, pu in f["lignes"]), 2)
        ecarts = []
        for ref, des, q, pu in f["lignes"]:
            ref_tarif = tarifs.get(des)
            if ref_tarif:
                ecarts.append(round((pu / ref_tarif - 1) * 100, 1))
        factures.append({
            "numero": f["numero"], "fournisseur": f["fournisseur"], "scan": f["scan"], "date": f["date"],
            "totalHt": f["totalHt"], "totalTtc": f["totalTtc"], "statut": statut_paiement(f["mention"]),
            "mention": f["mention"], "lignes": len(f["lignes"]),
            "calculJuste": abs(somme - f["totalHt"]) < 0.02,
            "ecartTarifMaxPct": max(ecarts, key=abs) if ecarts else None,
            "dansCompta": f["numero"] in pieces_compta,
        })

    # Alertes calculées.
    alertes = []
    for d in devis:
        if d["attestation"] == "non_fournie":
            alertes.append({"id": f"att-{d['numero']}", "severite": "critique", "module": "CRM",
                            "titre": f"{d['numero']} : TVA 5,5 % sans attestation",
                            "detail": f"{d['client']} ({d['ville']}), {d['montantHt']:.0f} € HT. Le PDF porte « Attestation TVA réduite : NON FOURNIE ».",
                            "source": d["remarque"].split(" · ")[-1], "action": "Demander l’attestation"})
    if doublons:
        alertes.append({"id": "doublons", "severite": "moderee", "module": "CRM",
                        "titre": f"{len(doublons)} doublons retirés du suivi",
                        "detail": f"Lignes saisies deux fois : {', '.join(doublons)}. {len(a_verifier)} autres lignes portent la remarque « doublon ? ».",
                        "source": "SUIVI DEVIS 2026", "action": "Vérifier"})
    if sans_reponse:
        plus_vieux = sans_reponse[0]
        alertes.append({"id": "sans-reponse", "severite": "moderee", "module": "CRM",
                        "titre": f"{len(sans_reponse)} devis sans réponse depuis plus de {SEUIL_SANS_REPONSE_J} jours",
                        "detail": f"Statut envoyé ou relancé. Le plus ancien : {plus_vieux['numero']} ({plus_vieux['client']}), du {date.fromisoformat(plus_vieux['date']):%d/%m/%Y}.",
                        "source": f"Seuil N = {SEUIL_SANS_REPONSE_J} j", "action": "Relancer"})
    for e in ecarts_pdf:
        alertes.append({"id": f"pdf-{e['numero']}", "severite": "moderee", "module": "CRM",
                        "titre": f"{e['numero']} : le PDF ne correspond pas au suivi",
                        "detail": f"Suivi : {e['suivi']}. PDF : {e['pdf']}.", "source": e["fichier"], "action": "Vérifier"})
    avoirs = [f for f in factures if f["statut"] == "avoir_attendu"]
    if avoirs:
        alertes.append({"id": "avoirs", "severite": "moderee", "module": "Comptabilité",
                        "titre": f"{len(avoirs)} avoirs fournisseurs attendus",
                        "detail": " et ".join(f"{f['numero']} ({f['fournisseur']})" for f in avoirs) + " portent la mention « voir avoir ».",
                        "source": "scans factures", "action": "Relancer les fournisseurs"})
    for f in factures:
        if f["mention"] and "12/03" in f["mention"] and f["date"] > "2026-03-12":
            alertes.append({"id": f"paiement-{f['numero']}", "severite": "moderee", "module": "Comptabilité",
                            "titre": f"{f['numero']} : date de paiement incohérente",
                            "detail": f"Mention « {f['mention']} » sur une facture datée du {date.fromisoformat(f['date']):%d/%m/%Y}.",
                            "source": f["scan"], "action": "Vérifier le règlement"})
    absentes = [f["numero"] for f in factures if not f["dansCompta"]]
    if absentes:
        alertes.append({"id": "compta-absentes", "severite": "moderee", "module": "Comptabilité",
                        "titre": f"{len(absentes)} factures scannées absentes de l’export comptable",
                        "detail": f"Aucune écriture pour {', '.join(absentes)}.",
                        "source": "export_compta_2026_cabinet.csv", "action": "Transmettre au cabinet"})
    pire = planning[0]
    alertes.append({"id": "planning", "severite": "info", "module": "Planning",
                    "titre": f"{pire['ouvrage']} : +{pire['ecartPct']:g} % d’heures réelles".replace(".", ","),
                    "detail": f"Sur {pire['poses']} poses terminées : {pire['reelles']:g} h réelles pour {pire['prevues']:g} h prévues. {notes_planning['reprise SAV']} reprises SAV au total sur l’année.",
                    "source": "planning poses 2026", "action": "Revoir le temps de pose"})
    if tva_inconnue:
        alertes.append({"id": "tva-inconnue", "severite": "info", "module": "CRM",
                        "titre": f"{len(tva_inconnue)} devis sans taux de TVA lisible",
                        "detail": "Colonne « TVA? » vide ou « ? » dans le suivi.", "source": "SUIVI DEVIS 2026", "action": "Compléter"})
    for n in notes:
        if n["statut"] == "a_analyser":
            alertes.append({"id": f"note-{n['id']}", "severite": "info", "module": "Devis",
                            "titre": f"Note {'vocale ' if n['source'] == 'vocal' else ''}à analyser",
                            "detail": f"{n['id']} ({n['client']}) attend l’extraction.", "source": n["fichier"], "action": "Analyser"})

    signes = [d for d in devis if d["statut"] == "signe"]
    resultat = {
        "genereLe": datetime.now().isoformat(timespec="seconds"),
        "aujourdhui": AUJOURDHUI.isoformat(),
        "regles": REGLES,
        "devis": sorted(devis, key=lambda d: d["date"] or "0000", reverse=True),
        "pipeline": pipeline,
        "kpi": {
            "lignesSuivi": len(devis) + len(doublons) - sum(1 for d in devis if d["origine"] == "pdf"),
            "devis": len(devis),
            "doublonsRetires": len(doublons),
            "enCours": sum(nb[s] for s in ("brouillon", "envoye", "en_attente", "relance")),
            "tauxSignature": round(nb["signe"] / (nb["signe"] + nb["refuse"] + nb["envoye"]) * 100, 1),
            "caSigne": round(sum(d["montantHt"] or 0 for d in signes)),
            "encaisse": sum(m["encaisse"] for m in compta),
            "sansReponse": len(sans_reponse),
        },
        "notes": notes,
        "compta": compta,
        "factures": factures,
        "planning": {"poses": nb_poses, "sansHeuresReelles": sans_reel, "parOuvrage": planning,
                     "notes": dict(notes_planning.most_common())},
        "alertes": alertes,
    }
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"{SORTIE.relative_to(RACINE)} : {len(devis)} devis, {len(alertes)} alertes, {len(factures)} factures")


if __name__ == "__main__":
    main()
