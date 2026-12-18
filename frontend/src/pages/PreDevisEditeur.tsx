/**
 * Saisie manuelle d'un pré-devis (routes /pre-devis/nouveau et /pre-devis/:numero).
 * Le front ne calcule aucun prix : chaque ligne est chiffrée par le moteur du backend.
 */
import { Fragment, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Check, ClipboardList, FileDown, Plus, Save, ScrollText, ShieldCheck, Trash2, UserRound, Wrench } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, Origine, PageHeader, Source, Tva } from '../components/ui'
import { api, type DevisDetail, type DevisEnregistre, type PreDevisChiffre, type PreDevisDemande } from '../api/client'
import { useApi } from '../api/useApi'
import { formatEur, formatNombre } from '../lib/format'
import { statutDevis } from '../lib/labels'
import type { StatutDevis } from '../data/types'

interface LigneSaisie {
  id: number
  ref: string
  quantite: number
  majorations: string[] // majorations propres à la ligne (hors majorations de chantier)
}

const ENVOYES: StatutDevis[] = ['envoye', 'en_attente', 'relance', 'signe']

/** Libellé court d'une majoration de pose, pour les cases à cocher. */
const COURT: Record<string, string> = {
  'MAJ-CHNT-DEPOSE-07': 'Dépose ancien dormant',
  'MAJ-CHNT-ACCES-08': 'Accès difficile',
  'MAJ-CHNT-CENTRE-09': 'Hyper-centre / ABF',
}

const controles = [
  { id: 'prix', label: 'Prix et quantités vérifiés' },
  { id: 'tva', label: 'Taux de TVA et règles RGE vérifiés' },
  { id: 'client', label: 'Coordonnées et objet du chantier vérifiés' },
]

let prochainId = 1
const nouvelleLigne = (): LigneSaisie => ({ id: prochainId++, ref: '', quantite: 1, majorations: [] })

/** Crée ou modifie un devis : lignes du catalogue, majorations de chantier, contexte TVA. */
export function PreDevisEditeur() {
  const { numero } = useParams()
  const navigate = useNavigate()
  const modification = !!numero

  const produits = useApi(api.produits)
  const regles = useApi(api.regles)
  const majorations = useMemo(
    () => (regles.data ?? []).filter((r) => r.code.startsWith('MAJ-')).sort((a, b) => a.code.localeCompare(b.code)),
    [regles.data],
  )
  const existant = useApi<DevisDetail | null>(() => (numero ? api.devisDetail(numero) : Promise.resolve(null)), [numero])

  const [client, setClient] = useState('')
  const [ville, setVille] = useState('')
  const [objet, setObjet] = useState('')
  const [logement, setLogement] = useState(true)
  const [localPro, setLocalPro] = useState(false)
  const [chantier, setChantier] = useState<string[]>([])
  const [lignes, setLignes] = useState<LigneSaisie[]>(() => [nouvelleLigne()])
  const [charge, setCharge] = useState(!modification)

  const [enregistre, setEnregistre] = useState<DevisEnregistre | null>(null)
  const [modifie, setModifie] = useState(false)
  const [coches, setCoches] = useState<Record<string, boolean>>({})
  const [envoi, setEnvoi] = useState(false)
  const [erreurEnvoi, setErreurEnvoi] = useState<string | null>(null)

  // Ouvre un devis existant : les majorations communes à toutes les lignes redeviennent des majorations de chantier.
  useEffect(() => {
    const d = existant.data
    if (!d) return
    const communes = d.lignes.length
      ? d.lignes.map((l) => l.majorations).reduce((acc, m) => acc.filter((c) => m.includes(c)))
      : []
    setClient(d.client)
    setVille(d.ville)
    setObjet(d.objet)
    setLogement(d.logementPlus2ans)
    setLocalPro(d.localPro)
    setChantier(communes)
    setLignes(
      d.lignes.map((l) => ({
        id: prochainId++,
        ref: l.ref,
        quantite: l.quantite,
        majorations: l.majorations.filter((c) => !communes.includes(c)),
      })),
    )
    setEnregistre(d)
    setModifie(false)
    setCharge(true)
  }, [existant.data])

  function changer<T>(setter: (v: T) => void) {
    return (v: T) => {
      setter(v)
      setModifie(true)
    }
  }
  const majLigne = (id: number, patch: Partial<LigneSaisie>) =>
    changer(setLignes)(lignes.map((l) => (l.id === id ? { ...l, ...patch } : l)))
  const basculer = (liste: string[], code: string) =>
    liste.includes(code) ? liste.filter((c) => c !== code) : [...liste, code]

  // Lignes complètes, dans l'ordre : ce sont elles que le moteur chiffre.
  const completes = lignes.filter((l) => l.ref && l.quantite > 0)
  const demande: PreDevisDemande = {
    lignes: completes.map((l) => ({ ref_produit: l.ref, quantite: l.quantite, majorations: l.majorations })),
    majorations_chantier: chantier,
    logement_plus_2ans: logement,
    local_pro: localPro,
  }
  const cle = JSON.stringify(demande)

  const [calcul, setCalcul] = useState<PreDevisChiffre | null>(null)
  const [erreurCalcul, setErreurCalcul] = useState<string | null>(null)
  const [calculEnCours, setCalculEnCours] = useState(false)
  useEffect(() => {
    if (!charge || demande.lignes.length === 0) {
      setCalcul(null)
      setErreurCalcul(null)
      return
    }
    let actif = true
    setCalculEnCours(true)
    const t = setTimeout(() => {
      api
        .calculerPreDevis(demande)
        .then((r) => {
          if (!actif) return
          setCalcul(r)
          setErreurCalcul(null)
        })
        .catch((e: Error) => actif && setErreurCalcul(e.message))
        .finally(() => actif && setCalculEnCours(false))
    }, 250)
    return () => {
      actif = false
      clearTimeout(t)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cle, charge])

  const chiffreParId = new Map(completes.map((l, i) => [l.id, calcul?.lignes[i]]))
  const fige = !!enregistre && ENVOYES.includes(enregistre.statut)
  const formulaireOk = client.trim() !== '' && completes.length > 0 && completes.length === lignes.length
  const valide = !!enregistre?.valide && !modifie
  const toutCoche = controles.every((c) => coches[c.id])

  async function enregistrer() {
    setEnvoi(true)
    setErreurEnvoi(null)
    try {
      if (enregistre) {
        setEnregistre(await api.modifierDevis(enregistre.numero, client.trim(), ville.trim(), objet.trim(), demande))
        setCoches({})
      } else {
        const cree = await api.creerDevis(client.trim(), ville.trim(), objet.trim(), demande)
        setEnregistre(cree)
        navigate(`/pre-devis/${encodeURIComponent(cree.numero)}`, { replace: true })
      }
      setModifie(false)
    } catch (e) {
      setErreurEnvoi((e as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  async function valider() {
    if (!enregistre) return
    setEnvoi(true)
    setErreurEnvoi(null)
    try {
      setEnregistre(await api.validerDevis(enregistre.numero))
    } catch (e) {
      setErreurEnvoi((e as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  async function supprimer() {
    if (!enregistre || !window.confirm(`Supprimer le devis ${enregistre.numero} ? Cette action est définitive.`)) return
    try {
      await api.supprimerDevis(enregistre.numero)
      navigate('/pre-devis')
    } catch (e) {
      setErreurEnvoi((e as Error).message)
    }
  }

  if (modification && !charge)
    return (
      <>
        <PageHeader eyebrow="Pré-devis" title={`Devis ${numero}`} />
        <Card>
          <EtatChargement chargement={existant.chargement} erreur={existant.erreur} recharger={existant.recharger} />
        </Card>
      </>
    )

  return (
    <>
      <PageHeader
        eyebrow={enregistre ? `Devis · ${enregistre.numero}` : 'Nouveau pré-devis'}
        title={client.trim() || 'Nouveau pré-devis'}
        description="Chaque ligne est chiffrée par le moteur du backend (prix, pose, TVA par règle). Toute modification d'un devis validé demande une nouvelle validation."
        actions={
          <>
            <Link to="/pre-devis" className="btn btn--ghost">
              <ArrowLeft aria-hidden /> Liste des devis
            </Link>
            {enregistre && !fige && (
              <button className="btn btn--secondary" onClick={supprimer}>
                <Trash2 aria-hidden /> Supprimer
              </button>
            )}
            {enregistre && (
              <Link to={`/devis/${encodeURIComponent(enregistre.numero)}`} className="btn btn--primary">
                <FileDown aria-hidden /> Voir le devis / PDF
              </Link>
            )}
          </>
        }
      />

      {fige && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="info" title={`Devis ${statutDevis[enregistre!.statut].label.toLowerCase()} : lecture seule`}>
            Un devis parti chez le client ne se modifie plus. Créez un nouveau pré-devis pour une nouvelle version.
          </Alert>
        </div>
      )}

      <fieldset disabled={fige} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
        <div className="grid grid--devis">
          <div className="stack">
            <Card title="Client et chantier" icon={<UserRound aria-hidden />}>
              <div className="stack">
                <div className="field">
                  <label htmlFor="client">Client *</label>
                  <input id="client" className="input" value={client} placeholder="M. et Mme Dupont"
                    onChange={(e) => changer(setClient)(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="ville">Ville</label>
                  <input id="ville" className="input" value={ville} placeholder="Angers"
                    onChange={(e) => changer(setVille)(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="objet">Objet</label>
                  <input id="objet" className="input" value={objet} placeholder="Remplacement des menuiseries"
                    onChange={(e) => changer(setObjet)(e.target.value)} />
                </div>
                <label className="check">
                  <input type="checkbox" checked={logement} onChange={(e) => changer(setLogement)(e.target.checked)} />
                  <span>Logement achevé depuis plus de 2 ans <span className="muted">(TVA réduite possible)</span></span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={localPro} onChange={(e) => changer(setLocalPro)(e.target.checked)} />
                  <span>Local professionnel <span className="muted">(TVA 20 %)</span></span>
                </label>
              </div>
            </Card>

            <Card title="Majorations de chantier" icon={<Wrench aria-hidden />} action={<Origine api />}>
              <div className="stack">
                <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>Appliquées à la pose de toutes les lignes.</span>
                <EtatChargement chargement={regles.chargement && !regles.data} erreur={regles.erreur} recharger={regles.recharger} />
                {majorations.map((m) => (
                  <label key={m.code} className="check" title={m.condition}>
                    <input type="checkbox" checked={chantier.includes(m.code)}
                      onChange={() => changer(setChantier)(basculer(chantier, m.code))} />
                    <span>
                      {COURT[m.code] ?? m.condition} <strong>+{formatNombre(m.majoration_pose_pct)} %</strong>
                      <br />
                      <Source rule>{m.code}</Source>
                    </span>
                  </label>
                ))}
              </div>
            </Card>
          </div>

          <div className="stack">
            <Card
              title="Lignes du devis"
              icon={<ClipboardList aria-hidden />}
              flush
              action={
                <div className="row">
                  <Origine api />
                </div>
              }
            >
              <EtatChargement chargement={produits.chargement && !produits.data} erreur={produits.erreur} recharger={produits.recharger} />
              <div className="table-wrap" style={{ opacity: calculEnCours ? 0.6 : 1, transition: 'opacity 150ms' }}>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Produit</th>
                      <th style={{ width: 80 }}>Qté</th>
                      <th className="right">Fourniture HT</th>
                      <th className="right">Pose HT</th>
                      <th>TVA</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {lignes.map((l) => {
                      const c = chiffreParId.get(l.id)
                      return (
                        <tr key={l.id}>
                          <td style={{ minWidth: 260 }}>
                            <select className="input" style={{ width: '100%' }} aria-label="Produit" value={l.ref}
                              onChange={(e) => majLigne(l.id, { ref: e.target.value })}>
                              <option value="">Choisir un produit…</option>
                              {(produits.data ?? []).map((p) => (
                                <option key={p.ref} value={p.ref}>{p.ref} · {p.designation}</option>
                              ))}
                            </select>
                            <div className="row" style={{ marginTop: 6, gap: 'var(--space-3)' }}>
                              {majorations.map((m) => (
                                <label key={m.code} className="check" style={{ fontSize: 'var(--text-xs)' }} title={m.condition}>
                                  <input
                                    type="checkbox"
                                    checked={chantier.includes(m.code) || l.majorations.includes(m.code)}
                                    disabled={chantier.includes(m.code)}
                                    onChange={() => majLigne(l.id, { majorations: basculer(l.majorations, m.code) })}
                                  />
                                  {COURT[m.code] ?? m.code} +{formatNombre(m.majoration_pose_pct)} %
                                </label>
                              ))}
                            </div>
                            {c && (
                              <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 4 }}>
                                PU {formatEur(c.puVenteHt)} · {formatNombre(c.heuresPose)} h de pose · {c.source}
                              </div>
                            )}
                          </td>
                          <td>
                            <input className="input" type="number" min={1} max={1000} style={{ width: 70 }}
                              aria-label="Quantité" value={l.quantite}
                              onChange={(e) => majLigne(l.id, { quantite: Math.max(0, Math.floor(Number(e.target.value))) })} />
                          </td>
                          <td className="right num">{c ? formatEur(c.totalFournitureHt) : '—'}</td>
                          <td className="right num">{c ? formatEur(c.totalPoseHt) : '—'}</td>
                          <td>
                            {c && (
                              <div className="stack" style={{ gap: 4 }} title={c.explicationTva}>
                                <Tva taux={c.tva} />
                                <Source rule>{c.regleTva}</Source>
                              </div>
                            )}
                          </td>
                          <td className="right">
                            <button className="btn btn--ghost btn--sm" aria-label="Retirer la ligne" title="Retirer la ligne"
                              disabled={lignes.length === 1}
                              onClick={() => changer(setLignes)(lignes.filter((x) => x.id !== l.id))}>
                              <Trash2 aria-hidden />
                            </button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
              <div style={{ padding: 'var(--space-4) var(--space-5)' }}>
                <button className="btn btn--secondary btn--sm" onClick={() => changer(setLignes)([...lignes, nouvelleLigne()])}>
                  <Plus aria-hidden /> Ajouter une ligne
                </button>
              </div>
            </Card>

            {erreurCalcul && <Alert tone="danger" title="Chiffrage impossible">{erreurCalcul}</Alert>}

            <Card title="Totaux" className="totals">
              {calcul ? (
                <dl className="sum">
                  <dt>Fournitures HT</dt>
                  <dd className="num">{formatEur(calcul.fournitureHt)}</dd>
                  <dt>Pose et dépose HT ({formatNombre(calcul.heures)} h)</dt>
                  <dd className="num">{formatEur(calcul.poseHt)}</dd>
                  <dt>Total HT</dt>
                  <dd className="num">{formatEur(calcul.totalHt)}</dd>
                  {calcul.tva.map((v) => (
                    <Fragment key={v.taux}>
                      <dt>TVA {formatNombre(v.taux)} %</dt>
                      <dd className="num">{formatEur(v.montant)}</dd>
                    </Fragment>
                  ))}
                  <dt className="sum__total">Total TTC</dt>
                  <dd className="sum__total num">{formatEur(calcul.totalTtc)}</dd>
                </dl>
              ) : (
                <div className="empty">Choisissez au moins un produit.</div>
              )}
            </Card>

            {calcul?.alertes.map((a) => (
              <Alert key={a} tone="warning" title="Accord fournisseur">{a}</Alert>
            ))}

            {calcul && calcul.mentions.length > 0 && (
              <Card title="Mentions obligatoires du devis" icon={<ScrollText aria-hidden />}>
                <ul className="mentions">
                  {calcul.mentions.map((m) => <li key={m}>{m}</li>)}
                </ul>
              </Card>
            )}

            <section className={valide ? 'card guard guard--ok' : 'card guard'}>
              <div className="guard__head">
                <ShieldCheck aria-hidden />
                <div>
                  <h3>
                    {valide
                      ? `Devis ${enregistre!.numero} validé par Bruno`
                      : enregistre && !modifie
                        ? `Devis ${enregistre.numero} enregistré · à valider`
                        : 'Enregistrer puis valider'}
                  </h3>
                  <p className="muted">
                    {valide ? (
                      <>
                        {formatEur(enregistre!.totalTtc)} TTC · statut « {statutDevis[enregistre!.statut].label} ». Le statut et
                        l'attestation se suivent depuis la <Link to="/pre-devis">liste des devis</Link>.
                      </>
                    ) : enregistre && modifie ? (
                      'Modifications non enregistrées : enregistrez pour rechiffrer le devis en base (il devra être revalidé).'
                    ) : enregistre ? (
                      `Enregistré en base (${formatEur(enregistre.totalTtc)} TTC). Cochez chaque contrôle pour le valider.`
                    ) : (
                      'Le devis est enregistré en brouillon, puis validé par Bruno avant tout envoi.'
                    )}
                  </p>
                </div>
              </div>
              {!fige && (
                <div className="guard__body">
                  {!formulaireOk && (
                    <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                      Renseignez le client et un produit sur chaque ligne pour enregistrer.
                    </span>
                  )}
                  {(!enregistre || modifie) && (
                    <button className="btn btn--primary" disabled={!formulaireOk || envoi || !!erreurCalcul} onClick={enregistrer}>
                      <Save aria-hidden /> {envoi ? 'Enregistrement…' : enregistre ? 'Enregistrer les modifications' : 'Enregistrer le brouillon'}
                    </button>
                  )}
                  {enregistre && !modifie && !valide && (
                    <>
                      {controles.map((c) => (
                        <label key={c.id} className="check">
                          <input type="checkbox" checked={!!coches[c.id]}
                            onChange={(e) => setCoches({ ...coches, [c.id]: e.target.checked })} />
                          {c.label}
                        </label>
                      ))}
                      <button className="btn btn--primary" disabled={!toutCoche || envoi} onClick={valider}>
                        <Check aria-hidden /> {envoi ? 'Validation…' : 'Valider le devis'}
                      </button>
                    </>
                  )}
                  {valide && <Badge tone="success">Prêt à envoyer</Badge>}
                  {erreurEnvoi && <Alert tone="danger" title="Action refusée">{erreurEnvoi}</Alert>}
                </div>
              )}
            </section>
          </div>
        </div>
      </fieldset>
    </>
  )
}
