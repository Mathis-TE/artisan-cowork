import time
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from neo4j.exceptions import DriverError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from . import schemas
from .database import get_db
from .engine import pricing
from .engine.alerts import accord_en_vigueur, alerte_accord
from .engine.tva import DecisionTva, decider_tva
from .graph import raisonnement
from .graph.ontologie import CONDITIONS_NON_VERIFIABLES, FAMILLE_PAR_CATEGORIE
from .models import Accord, Devis, DevisLigne, Produit, Regle

router = APIRouter()

TRANSITIONS_STATUT: dict[str, set[str]] = {
    "brouillon": {"envoye", "refuse"},
    "envoye": {"en_attente", "relance", "brouillon", "signe", "refuse"},
    "en_attente": {"envoye", "relance", "brouillon", "signe", "refuse"},
    "relance": {"relance", "brouillon", "signe", "refuse"},
    "signe": set(),
    "refuse": set(),
}


# ---------- Référentiel ----------
@router.get("/produits", response_model=list[schemas.ProduitOut], tags=["Référentiel"])
def lister_produits(categorie: str | None = None, db: Session = Depends(get_db)):
    q = select(Produit).options(joinedload(Produit.fournisseur)).order_by(Produit.ref)
    if categorie:
        q = q.where(Produit.categorie.ilike(f"%{categorie}%"))
    return [
        schemas.ProduitOut(**{c: getattr(p, c) for c in (
            "ref", "categorie", "designation", "dimensions", "prix_achat_ht", "coef_marge",
            "temps_pose_h", "taux_horaire_pose", "uw", "source")}, fournisseur=p.fournisseur.nom)
        for p in db.scalars(q).unique()
    ]


@router.get("/regles", response_model=list[schemas.RegleOut], tags=["Référentiel"])
def lister_regles(db: Session = Depends(get_db)):
    return db.scalars(select(Regle).order_by(Regle.code)).all()


@router.get("/accords", response_model=list[schemas.AccordOut], tags=["Référentiel"])
def lister_accords(aujourdhui: date | None = None, db: Session = Depends(get_db)):
    jour = aujourdhui or date.today()
    nb_produits = dict(db.execute(select(Produit.fournisseur_id, func.count()).group_by(Produit.fournisseur_id)).all())
    accords = db.scalars(select(Accord).options(joinedload(Accord.fournisseur))).unique()
    return [
        schemas.AccordOut(
            fournisseur=a.fournisseur.nom, actif=accord_en_vigueur(a, jour),
            remise_pct=a.remise_pct if accord_en_vigueur(a, jour) else 0,
            date_fin=a.date_fin, produits=nb_produits.get(a.fournisseur_id, 0), note=a.note,
        )
        for a in accords
    ]


# ---------- Alertes ----------
@router.get("/alertes", response_model=list[schemas.AlerteOut], tags=["Alertes"])
def lister_alertes(aujourdhui: date | None = None, db: Session = Depends(get_db)):
    jour = aujourdhui or date.today()
    alertes: list[schemas.AlerteOut] = []
    for a in db.scalars(select(Accord).options(joinedload(Accord.fournisseur))).unique():
        info = alerte_accord(a, jour)
        if info:
            alertes.append(schemas.AlerteOut(
                id=f"accord-{a.id}", severite=info["severite"], module="Partenariats", titre=info["titre"],
                detail=f"Palier {info['palier']} — fin d'accord le {a.date_fin}" if a.date_fin else "Date de fin manquante",
                source=f"Référentiel · Accords_Fournisseurs · {a.fournisseur.nom}",
            ))
    for d in db.scalars(select(Devis)):
        if d.attestation_tva in ("a_fournir", "non_fournie") and d.statut in ("signe", "envoye", "en_attente", "relance"):
            alertes.append(schemas.AlerteOut(
                id=f"attestation-{d.numero}", severite="critique" if d.statut == "signe" else "moderee",
                module="Devis", titre=f"{d.numero} : attestation de TVA non reçue",
                detail="TVA réduite appliquée sans attestation du client.", source=f"Devis {d.numero}",
            ))
    ordre = {"critique": 0, "moderee": 1, "info": 2}
    return sorted(alertes, key=lambda x: ordre[x.severite])


# ---------- Pré-devis (moteur déterministe) ----------
def marquer_graphe_injoignable(driver, duree_s: float = 120.0) -> None:
    """Disjoncteur : pendant `duree_s`, le calcul des devis n'interroge plus Neo4j et utilise engine/tva.py."""
    driver._injoignable_jusqua = time.monotonic() + duree_s


def _decider_tva_unifie(
    p: Produit,
    regles: dict,
    logement_plus_2ans: bool,
    local_pro: bool,
    driver=None,
) -> tuple[DecisionTva, bool]:
    """Interroge d'abord le graphe Neo4j si disponible, sinon bascule sur engine/tva.py."""
    # disjoncteur : si Neo4j vient d'être injoignable, on ne le réinterroge pas à chaque requête
    if driver is not None and time.monotonic() < getattr(driver, "_injoignable_jusqua", 0.0):
        driver = None
    graphe_ok = driver is not None
    if driver is not None:
        try:
            ctx = raisonnement.contextes_depuis(logement_plus_2ans, local_pro)
            graph_dec = raisonnement.regle_tva(driver, p.ref, ctx)
            if graph_dec is not None and graph_dec.code in regles:
                reserves = list(CONDITIONS_NON_VERIFIABLES.get(graph_dec.code, []))
                explication = " ; ".join(graph_dec.justification) if graph_dec.justification else ""
                return (
                    DecisionTva(
                        taux=Decimal(str(graph_dec.taux_tva)),
                        code_regle=graph_dec.code,
                        explication=explication,
                        reserves=reserves,
                    ),
                    True,
                )
        except Exception as exc:
            graphe_ok = False
            if isinstance(exc, (DriverError, OSError)):
                marquer_graphe_injoignable(driver)
    decision = decider_tva(
        p.categorie,
        Decimal(str(p.uw)) if p.uw is not None else None,
        regles,
        logement_plus_2ans,
        local_pro,
    )
    return decision, graphe_ok


def _suggestions_equivalents_pour(
    p: Produit,
    tous_produits: list[Produit],
    accords_actifs_par_fournisseur: dict[int, Accord],
) -> str | None:
    """Propose des équivalents catalogue avec accord partenaire actif (ou fabrication interne)."""
    famille = FAMILLE_PAR_CATEGORIE.get(p.categorie)
    meme_cat_actifs = [
        eq for eq in tous_produits
        if eq.ref != p.ref
        and eq.categorie == p.categorie
        and eq.fournisseur_id in accords_actifs_par_fournisseur
    ]
    meme_cat_interne = [
        eq for eq in tous_produits
        if eq.ref != p.ref
        and eq.categorie == p.categorie
        and eq.fournisseur.interne
    ]
    meme_famille_actifs = [
        eq for eq in tous_produits
        if eq.ref != p.ref
        and eq.categorie != p.categorie
        and famille is not None
        and FAMILLE_PAR_CATEGORIE.get(eq.categorie) == famille
        and eq.fournisseur_id in accords_actifs_par_fournisseur
    ]
    candidats = meme_cat_actifs + meme_cat_interne + meme_famille_actifs
    if not candidats:
        return None
    details = []
    for eq in candidats[:4]:
        if eq.fournisseur_id in accords_actifs_par_fournisseur:
            rem = accords_actifs_par_fournisseur[eq.fournisseur_id].remise_pct
            details.append(f"{eq.ref} ({eq.fournisseur.nom}, accord actif -{rem:g}%)")
        else:
            details.append(f"{eq.ref} ({eq.fournisseur.nom}, fabrication interne)")
    return f"Équivalent(s) partenaire actif pour {p.ref} ({p.fournisseur.nom}) : " + ", ".join(details)


def _calculer(payload: schemas.PreDevisIn, db: Session, jour: date, driver=None):
    regles = {r.code: r for r in db.scalars(select(Regle))}
    codes_maj_valides = {c for c, r in regles.items() if c.startswith("MAJ-")}
    accords = list(db.scalars(select(Accord).options(joinedload(Accord.fournisseur))).unique())
    accords_actifs_par_fournisseur = {a.fournisseur_id: a for a in accords if accord_en_vigueur(a, jour)}
    tous_produits: list[Produit] | None = None
    driver_actif = driver

    lignes_calc, lignes_out = [], []
    alertes, alertes_bloquantes, suggestions_equivalents, mentions = [], [], [], []

    for l in payload.lignes:
        p = db.scalar(select(Produit).options(joinedload(Produit.fournisseur)).where(Produit.ref == l.ref_produit))
        if not p:
            raise HTTPException(404, f"Produit inconnu : {l.ref_produit}")
        codes = sorted(set(l.majorations) | set(payload.majorations_chantier))
        inconnus = [c for c in codes if c not in codes_maj_valides]
        if inconnus:
            raise HTTPException(422, f"Majoration inconnue : {', '.join(inconnus)}")

        ligne_logement_2ans = payload.logement_plus_2ans if l.logement_plus_2ans is None else l.logement_plus_2ans
        ligne_local_pro = payload.local_pro if l.local_pro is None else l.local_pro

        decision, graphe_ok = _decider_tva_unifie(
            p, regles, ligne_logement_2ans, ligne_local_pro, driver=driver_actif,
        )
        if not graphe_ok:
            driver_actif = None

        accord_actif = None if p.fournisseur.interne else accords_actifs_par_fournisseur.get(p.fournisseur_id)
        remise_fournisseur_pct = Decimal(str(accord_actif.remise_pct)) if accord_actif else Decimal("0")

        calc = pricing.calculer_ligne(
            pricing.ProduitCalc(p.ref, Decimal(str(p.prix_achat_ht)), Decimal(str(p.coef_marge)),
                                Decimal(str(p.temps_pose_h)), Decimal(str(p.taux_horaire_pose))),
            l.quantite, {c: Decimal(str(regles[c].majoration_pose_pct)) for c in codes},
            decision.taux, decision.code_regle,
            remise_fournisseur_pct=remise_fournisseur_pct,
            coef_marge_manuel=l.coef_marge_manuel,
        )
        lignes_calc.append(calc)
        lignes_out.append(schemas.LigneOut(
            ref_produit=p.ref, designation=p.designation, quantite=l.quantite, pu_vente_ht=calc.pu_vente_ht,
            total_fourniture_ht=calc.total_fourniture_ht, heures_pose=calc.heures_totales,
            total_pose_ht=calc.total_pose_ht, taux_tva=calc.taux_tva, code_regle_tva=calc.code_regle_tva,
            explication_tva=decision.explication, majorations=codes, source_catalogue=p.source,
            prix_achat_net_ht=calc.prix_achat_net_ht, coef_marge_applique=calc.coef_marge_applique,
            pu_vente_bruno_ht=calc.pu_vente_bruno_ht, taux_marge_reelle_pct=calc.taux_marge_reelle_pct,
            reserves_tva=list(decision.reserves),
        ))
        m = regles[decision.code_regle].mention_obligatoire
        if decision.taux < Decimal("20") and m and m not in mentions:
            mentions.append(m)
        if not p.fournisseur.interne and accord_actif is None:
            msg = f"{p.fournisseur.nom} : pas d'accord en vigueur, remise négociée non applicable ({p.ref})"
            if msg not in alertes:
                alertes.append(msg)
            if tous_produits is None:
                tous_produits = list(
                    db.scalars(select(Produit).options(joinedload(Produit.fournisseur)).order_by(Produit.ref)).unique()
                )
            sugg = _suggestions_equivalents_pour(p, tous_produits, accords_actifs_par_fournisseur)
            if sugg and sugg not in suggestions_equivalents:
                suggestions_equivalents.append(sugg)

    for item in payload.hors_catalogue:
        libelle = item.strip()
        if not libelle:
            continue
        msg_hc = f"Ouvrage hors catalogue — demande de prix fournisseur requise : {libelle}"
        if msg_hc not in alertes_bloquantes:
            alertes_bloquantes.append(msg_hc)
        if msg_hc not in alertes:
            alertes.append(msg_hc)

    t = pricing.totaux(lignes_calc)
    if payload.budget_cible_ttc is not None and t["total_ttc"] > payload.budget_cible_ttc:
        ecart = pricing.arrondi(t["total_ttc"] - payload.budget_cible_ttc)
        msg_budget = (
            f"Dépassement du budget cible client ({t['total_ttc']} € TTC > "
            f"{payload.budget_cible_ttc} € TTC, écart +{ecart} €)"
        )
        if msg_budget not in alertes:
            alertes.append(msg_budget)

    return schemas.PreDevisOut(
        lignes=lignes_out, fourniture_ht=t["fourniture_ht"], pose_ht=t["pose_ht"], heures=t["heures"],
        total_ht=t["total_ht"], tva=[schemas.TvaVentilee(**x) for x in t["tva"]], total_ttc=t["total_ttc"],
        mentions_obligatoires=mentions, alertes=alertes,
        alertes_bloquantes=alertes_bloquantes, suggestions_equivalents=suggestions_equivalents,
    )


@router.post("/pre-devis/calculer", response_model=schemas.PreDevisOut, tags=["Pré-devis"])
def calculer_pre_devis(
    payload: schemas.PreDevisIn,
    request: Request,
    aujourdhui: date | None = None,
    db: Session = Depends(get_db),
):
    """Chiffre un pré-devis. Rien n'est enregistré : c'est un calcul à blanc."""
    driver = getattr(request.app.state, "graphe", None)
    return _calculer(payload, db, aujourdhui or date.today(), driver=driver)


# ---------- Devis ----------
@router.get("/devis", response_model=list[schemas.DevisOut], tags=["Devis"])
def lister_devis(statut: schemas.StatutDevis | None = None, db: Session = Depends(get_db)):
    q = select(Devis).order_by(Devis.date_emission.desc(), Devis.numero.desc())
    if statut:
        q = q.where(Devis.statut == statut)
    return db.scalars(q).all()


# Une fois parti chez le client, un devis ne se modifie plus et ne se supprime plus (traçabilité).
STATUTS_ENVOYES = ("envoye", "en_attente", "relance", "signe")


def _prochain_numero(db: Session, annee: int) -> str:
    """Numéro suivant le plus grand de l'année : jamais réattribué, même après une suppression."""
    prefixe = f"D{annee}-"
    suffixes = [int(n.removeprefix(prefixe)) for n in db.scalars(select(Devis.numero).where(Devis.numero.like(f"{prefixe}%")))
                if n.removeprefix(prefixe).isdigit()]
    max_id = db.scalar(select(func.max(Devis.id))) or 0
    prochain = max(max(suffixes, default=100) + 1, 100 + max_id + 1)
    return f"{prefixe}{prochain:03d}"


def _appliquer_chiffrage(d: Devis, payload: schemas.DevisCreate, db: Session, driver=None) -> None:
    """Chiffre le pré-devis avec le moteur et recopie client, contexte, lignes et totaux dans le devis."""
    calc = _calculer(payload.pre_devis, db, date.today(), driver=driver)
    avec_tva_reduite = any(t.taux < Decimal("20") for t in calc.tva)
    regles = {r.code: r for r in db.scalars(select(Regle))}
    d.client, d.ville, d.objet = payload.client, payload.ville, payload.objet
    d.logement_plus_2ans, d.local_pro = payload.pre_devis.logement_plus_2ans, payload.pre_devis.local_pro
    d.total_ht, d.total_ttc = calc.total_ht, calc.total_ttc
    if not avec_tva_reduite:
        d.attestation_tva = "non_applicable"
    elif d.attestation_tva in (None, "non_applicable"):
        d.attestation_tva = "a_fournir"
    d.lignes = [DevisLigne(
        produit_ref=l.ref_produit, quantite=l.quantite,
        pu_achat_ht=l.prix_achat_net_ht, coef_marge=l.coef_marge_applique,
        pu_vente_ht=l.pu_vente_ht, total_fourniture_ht=l.total_fourniture_ht,
        heures_pose=l.heures_pose, total_pose_ht=l.total_pose_ht,
        taux_tva=float(l.taux_tva), code_regle_tva=l.code_regle_tva, majorations=",".join(l.majorations),
        majoration_mo_pct=float(sum((Decimal(str(regles[c].majoration_pose_pct)) for c in l.majorations if c in regles), Decimal(0))),
    ) for l in calc.lignes]


def enregistrer_brouillon(payload: schemas.DevisCreate, db: Session, driver=None) -> Devis:
    """Crée le devis en brouillon, chiffré par le moteur (aussi utilisé par le devis vocal)."""
    devis = Devis(numero=_prochain_numero(db, date.today().year), date_emission=date.today(),
                  statut="brouillon", attestation_tva="non_applicable")
    _appliquer_chiffrage(devis, payload, db, driver=driver)
    db.add(devis)
    db.commit()
    return devis


@router.post("/devis", response_model=schemas.DevisOut, status_code=201, tags=["Devis"])
def creer_devis(payload: schemas.DevisCreate, request: Request, db: Session = Depends(get_db)):
    """Enregistre un devis en brouillon, chiffré par le moteur. Il devra être validé avant envoi."""
    driver = getattr(request.app.state, "graphe", None)
    return enregistrer_brouillon(payload, db, driver=driver)


@router.put("/devis/{numero}", response_model=schemas.DevisOut, tags=["Devis"])
def modifier_devis(numero: str, payload: schemas.DevisCreate, request: Request, db: Session = Depends(get_db)):
    """Remplace client, lignes et contexte, puis rechiffre. La validation de Bruno est retirée :
    un devis modifié doit être revalidé. Refusé (409) une fois le devis envoyé."""
    d = _devis_ou_404(numero, db)
    if d.statut in STATUTS_ENVOYES:
        raise HTTPException(409, f"Devis {d.statut} : il ne se modifie plus. Créez un nouveau devis.")
    driver = getattr(request.app.state, "graphe", None)
    _appliquer_chiffrage(d, payload, db, driver=driver)
    d.valide_par_bruno = False
    db.commit()
    return d


@router.delete("/devis/{numero}", status_code=204, tags=["Devis"])
def supprimer_devis(numero: str, db: Session = Depends(get_db)):
    """Supprime un devis jamais envoyé (brouillon, refusé). Refusé (409) sinon."""
    d = _devis_ou_404(numero, db)
    if d.statut in STATUTS_ENVOYES:
        raise HTTPException(409, f"Devis {d.statut} : il ne se supprime pas (traçabilité). Passez-le en « refusé ».")
    db.delete(d)
    db.commit()


@router.patch("/devis/{numero}/attestation", response_model=schemas.DevisOut, tags=["Devis"])
def changer_attestation(numero: str, payload: schemas.AttestationIn, db: Session = Depends(get_db)):
    """Suivi de l'attestation de TVA réduite (reçue ou non du client)."""
    d = _devis_ou_404(numero, db)
    if d.attestation_tva == "non_applicable" and payload.attestation_tva != "non_applicable":
        raise HTTPException(409, "Aucune ligne à TVA réduite : pas d'attestation à suivre sur ce devis.")
    d.attestation_tva = payload.attestation_tva
    db.commit()
    return d


def _devis_ou_404(numero: str, db: Session) -> Devis:
    d = db.scalar(select(Devis).where(Devis.numero == numero))
    if not d:
        raise HTTPException(404, f"Devis introuvable : {numero}")
    return d


@router.get("/devis/{numero}", response_model=schemas.DevisDetailOut, tags=["Devis"])
def detail_devis(numero: str, db: Session = Depends(get_db)):
    """Devis complet (lignes, ventilation TVA, mentions) pour éditer le document client."""
    d = db.scalar(
        select(Devis).where(Devis.numero == numero)
        .options(joinedload(Devis.lignes).joinedload(DevisLigne.produit))
    )
    if not d:
        raise HTTPException(404, f"Devis introuvable : {numero}")
    regles = {r.code: r for r in db.scalars(select(Regle))}
    lignes_calc, lignes_out, mentions = [], [], []
    for l in sorted(d.lignes, key=lambda x: x.id):
        p = l.produit
        taux_h = Decimal(str(p.taux_horaire_pose))
        heures_base = Decimal(str(p.temps_pose_h)) * l.quantite
        heures = Decimal(str(l.heures_pose))
        total_pose = pricing.arrondi(Decimal(str(l.total_pose_ht)))
        codes = [c for c in l.majorations.split(",") if c]
        majoration = None
        if codes and heures > heures_base:
            pose_base = pricing.arrondi(heures_base * taux_h)
            majoration = schemas.MajorationLigneOut(
                codes=codes,
                libelle=" · ".join(regles[c].condition if c in regles else c for c in codes),
                pct=sum((Decimal(str(regles[c].majoration_pose_pct)) for c in codes if c in regles), Decimal(0)),
                heures=heures - heures_base,
                montant_ht=total_pose - pose_base,  # la somme des deux lignes retombe sur le total stocké
            )
        else:
            pose_base, heures_base = total_pose, heures
        taux_tva = Decimal(str(l.taux_tva))
        lignes_out.append(schemas.LigneDevisOut(
            ref_produit=p.ref, designation=p.designation, categorie=p.categorie, dimensions=p.dimensions,
            uw=p.uw, quantite=l.quantite, pu_vente_ht=l.pu_vente_ht, total_fourniture_ht=l.total_fourniture_ht,
            taux_horaire_pose=taux_h, heures_base=heures_base, montant_pose_base_ht=pose_base,
            majorations=codes, majoration=majoration, heures_pose=heures, total_pose_ht=total_pose,
            taux_tva=taux_tva, code_regle_tva=l.code_regle_tva,
        ))
        lignes_calc.append(pricing.LigneCalculee(
            ref=p.ref, quantite=l.quantite, pu_vente_ht=Decimal(str(l.pu_vente_ht)),
            total_fourniture_ht=pricing.arrondi(Decimal(str(l.total_fourniture_ht))), heures_base=heures_base,
            heures_totales=heures, total_pose_ht=total_pose, taux_tva=taux_tva, code_regle_tva=l.code_regle_tva,
        ))
        regle = regles.get(l.code_regle_tva)
        if regle and taux_tva < Decimal("20") and regle.mention_obligatoire and regle.mention_obligatoire not in mentions:
            mentions.append(regle.mention_obligatoire)
    t = pricing.totaux(lignes_calc)
    base = schemas.DevisOut.model_validate(d).model_dump()
    return schemas.DevisDetailOut(
        **base, lignes=lignes_out, fourniture_ht=t["fourniture_ht"], pose_ht=t["pose_ht"], heures=t["heures"],
        tva=[schemas.TvaVentilee(**x) for x in t["tva"]], mentions_obligatoires=mentions,
    )


@router.post("/devis/{numero}/valider", response_model=schemas.DevisOut, tags=["Devis"])
def valider_devis(numero: str, db: Session = Depends(get_db)):
    """Validation humaine par Bruno (garde-fou obligatoire avant tout envoi)."""
    d = _devis_ou_404(numero, db)
    d.valide_par_bruno = True
    db.commit()
    return d


@router.patch("/devis/{numero}/statut", response_model=schemas.DevisOut, tags=["Devis"])
def changer_statut(numero: str, payload: schemas.StatutIn, db: Session = Depends(get_db)):
    d = _devis_ou_404(numero, db)
    if payload.statut in STATUTS_ENVOYES and not d.valide_par_bruno:
        raise HTTPException(409, "Devis non validé par Bruno : envoi bloqué (garde-fou).")
    if payload.statut != d.statut and payload.statut not in TRANSITIONS_STATUT.get(d.statut, set()):
        raise HTTPException(409, f"Transition interdite : {d.statut} -> {payload.statut}.")
    d.statut = payload.statut
    if payload.statut == "relance":
        d.nb_relances += 1
    db.commit()
    return d
