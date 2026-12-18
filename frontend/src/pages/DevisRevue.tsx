/**
 * Devis assisté (route /affaires/:id/devis) : le copilote propose un devis à partir des notes de l'affaire,
 * Bruno répond aux questions manquantes, vérifie chaque ligne puis valide.
 */
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, CircleHelp, FileCheck2, ListChecks, NotebookPen, Pencil, RefreshCw, Wand2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader, Source } from '../components/ui'
import { CopiloteDevis } from '../components/CopiloteDevis'
import { BoutonModifier, LignesDevis } from '../components/LignesDevis'
import {
  affaires as api,
  appliquerModifications,
  AUCUNE_MODIFICATION,
  CHAMPS_CONTEXTE,
  devisAssiste,
  estSansModification,
  libelleContexte,
  modificationsDepuisSaisie,
  ORIGINES,
  type Brouillon,
  type Contexte,
  type Extraction,
  type LigneSaisie,
  type Modifications,
} from '../api/affaires'
import { api as apiCatalogue } from '../api/client'
import { useApi } from '../api/useApi'
import { formatEur, formatNombre } from '../lib/format'

interface Calcul {
  extraction?: Extraction // absente : le copilote relit les notes ; présente : le moteur recalcule seul
  complement?: string
  reponses?: Partial<Contexte>
  modifications?: Modifications
  garder?: string[] // lignes qui restent vérifiées ; absent : tout est à revérifier
}

/** Revue du devis proposé par le copilote : Bruno répond aux questions, vérifie chaque ligne, puis valide. */
export function DevisRevue() {
  const id = Number(useParams().id)
  const naviguer = useNavigate()
  const affaire = useApi(() => api.detail(id), [id])
  const [choisies, setChoisies] = useState<number[] | null>(null)
  const [complement, setComplement] = useState('')
  const [brouillon, setBrouillon] = useState<Brouillon | null>(null)
  const [reponses, setReponses] = useState<Partial<Contexte>>({})
  const [verifies, setVerifies] = useState<Set<string>>(new Set())
  const [enCours, setEnCours] = useState<string | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [modifs, setModifs] = useState<Modifications>(AUCUNE_MODIFICATION)
  const [edition, setEdition] = useState<LigneSaisie[] | null>(null)
  const [contexteSaisi, setContexteSaisi] = useState<Contexte | null>(null)
  const produits = useApi(() => apiCatalogue.produits(), [])

  const a = affaire.data
  const notesIds = choisies ?? a?.notes.map((n) => n.id) ?? []

  useEffect(() => {
    document.title = a ? `Devis assisté · ${a.client_nom}` : 'Devis assisté'
  }, [a])

  async function calculer(libelle: string, c: Calcul = {}) {
    const m = c.modifications ?? modifs
    const texte = c.complement ?? complement
    const rep = c.reponses && Object.keys(c.reponses).length ? c.reponses : undefined
    setEnCours(libelle)
    setErreur(null)
    try {
      let b = await devisAssiste.brouillon(id, notesIds, texte, rep, c.extraction)
      if (!c.extraction && !estSansModification(m)) {
        // Nouvelle lecture du copilote : les modifications de Bruno y sont réappliquées, sans rappeler le modèle.
        b = await devisAssiste.brouillon(id, notesIds, texte, undefined, appliquerModifications(b.extraction, m))
      }
      setBrouillon(b)
      setModifs(m)
      setReponses({})
      setEdition(null)
      setContexteSaisi(null)
      // une nouvelle lecture ou un nouveau contexte demande une nouvelle vérification ; une modification de ligne,
      // seulement celle des lignes changées
      setVerifies(new Set(c.garder ? [...verifies].filter((r) => c.garder!.includes(r)) : []))
    } catch (e) {
      setErreur((e as Error).message)
    } finally {
      setEnCours(null)
    }
  }

  async function valider() {
    if (!brouillon?.pre_devis_in || !a) return
    setEnCours('valider')
    setErreur(null)
    try {
      const contexte = { logement_plus_2ans: brouillon.contexte.logement_plus_2ans, local_pro: brouillon.contexte.local_pro }
      const d = await devisAssiste.valider(id, brouillon.pre_devis_in, notesIds, a.titre, contexte)
      naviguer(`/devis/${d.numero}?imprimer=1`)
    } catch (e) {
      setErreur((e as Error).message)
      setEnCours(null)
    }
  }

  const lignes = brouillon?.chiffrage?.lignes ?? []

  function enregistrerLignes(saisie: LigneSaisie[]) {
    if (!brouillon) return
    const { modifications, changees } = modificationsDepuisSaisie(modifs, lignes, saisie)
    calculer('modifier', {
      extraction: appliquerModifications(brouillon.extraction, modifications),
      modifications,
      garder: [...verifies].filter((r) => !changees.includes(r)),
    })
  }

  function enregistrerContexte() {
    if (!brouillon || !contexteSaisi) return
    const changes = Object.fromEntries(
      CHAMPS_CONTEXTE.filter(({ champ }) => contexteSaisi[champ] !== brouillon.contexte[champ]).map(({ champ }) => [
        champ,
        contexteSaisi[champ],
      ]),
    ) as Partial<Contexte>
    if (Object.keys(changes).length === 0) return setContexteSaisi(null)
    calculer('contexte', { extraction: brouillon.extraction, reponses: changes })
  }

  const relancer = () => calculer('generer')
  const modifiees = new Set(Object.keys(modifs.lignes))
  const toutVerifie = lignes.length > 0 && lignes.every((l) => verifies.has(l.ref_produit))
  const peutValider = !!brouillon && toutVerifie && !brouillon.tva_bloquee && brouillon.questions_contexte.length === 0
  const reponsesCompletes = brouillon?.questions_contexte.every((q) => reponses[q.champ] !== undefined) ?? false

  return (
    <>
      <div>
        <Link to={a ? `/clients/${a.client_id}` : '/affaires'} className="btn btn--ghost btn--sm">
          <ArrowLeft aria-hidden /> Fiche client
        </Link>
      </div>
      <EtatChargement chargement={affaire.chargement && !a} erreur={affaire.erreur} recharger={affaire.recharger} />
      {a && (
        <>
          <PageHeader
            eyebrow={`Devis assisté · ${a.client_nom}`}
            title={`Devis assisté : ${a.titre}`}
            description="Le copilote lit vos notes, le moteur chiffre avec le référentiel. Vérifiez chaque ligne avant de valider."
          />
          {erreur && (
            <div style={{ marginBottom: 'var(--space-4)' }}>
              <Alert tone="danger" title="Action refusée">{erreur}</Alert>
            </div>
          )}
          <div className="revue">
            <Card title="Notes utilisées" icon={<NotebookPen aria-hidden />}>
              <div className="stack">
                {a.notes.length === 0 && <p className="muted">Aucune note : ajoutez-en depuis la fiche client, ou écrivez ci-dessous.</p>}
                {a.notes.map((n) => (
                  <label key={n.id} className="check revue__note">
                    <input
                      type="checkbox"
                      checked={notesIds.includes(n.id)}
                      onChange={() =>
                        setChoisies(notesIds.includes(n.id) ? notesIds.filter((x) => x !== n.id) : [...notesIds, n.id])
                      }
                    />
                    <span>
                      <Badge plain>{ORIGINES[n.origine]}</Badge> {n.texte}
                    </span>
                  </label>
                ))}
                <div className="field">
                  <label htmlFor="complement">Complément</label>
                  <textarea
                    id="complement"
                    className="input"
                    rows={3}
                    placeholder="Ce qui manque dans les notes : « maison de 1985 », « ajouter 2 volets »…"
                    value={complement}
                    onChange={(e) => setComplement(e.target.value)}
                  />
                </div>
                <button
                  className="btn btn--primary"
                  disabled={!!enCours || (notesIds.length === 0 && !complement.trim())}
                  onClick={relancer}
                >
                  <Wand2 aria-hidden /> {enCours === 'generer' ? 'Lecture des notes…' : brouillon ? 'Relancer le copilote' : 'Générer le devis'}
                </button>
                {!estSansModification(modifs) && (
                  <p className="muted">Vos modifications de lignes sont gardées si vous relancez le copilote.</p>
                )}
              </div>
            </Card>

            <div className="stack">
              {!brouillon && (
                <Card>
                  <div className="empty">Choisissez les notes puis « Générer le devis ».</div>
                </Card>
              )}
              {brouillon && (
                <>
                  {brouillon.extraction.methode === 'secours' && (
                    <Alert tone="warning" title="Extraction simplifiée, sans le copilote">
                      Les produits ont été repérés par leurs appellations courantes. Vérifiez chaque ligne.
                    </Alert>
                  )}
                  {brouillon.alertes
                    .filter((x) => !x.startsWith('Copilote indisponible'))
                    .map((x) => (
                      <Alert key={x} tone="warning" title={x} />
                    ))}

                  {brouillon.questions_contexte.length > 0 && (
                    <Card title="Questions à trancher" icon={<CircleHelp aria-hidden />}>
                      <div className="stack">
                        <p className="muted">Sans ces réponses, le taux de TVA ne peut pas être décidé.</p>
                        {brouillon.questions_contexte.map((q) => (
                          <fieldset key={q.champ} className="question" aria-label={q.question}>
                            <legend>{q.question}</legend>
                            {[true, false].map((v) => (
                              <label key={String(v)} className="check">
                                <input
                                  type="radio"
                                  name={q.champ}
                                  checked={reponses[q.champ] === v}
                                  onChange={() => setReponses({ ...reponses, [q.champ]: v })}
                                />
                                {v ? 'Oui' : 'Non'}
                              </label>
                            ))}
                          </fieldset>
                        ))}
                        <button
                          className="btn btn--primary btn--sm"
                          disabled={!reponsesCompletes || !!enCours}
                          onClick={() => calculer('recalculer', { extraction: brouillon.extraction, reponses })}
                        >
                          <RefreshCw aria-hidden /> Recalculer
                        </button>
                      </div>
                    </Card>
                  )}

                  <Card
                    title="Chantier"
                    icon={<BookOpen aria-hidden />}
                    action={
                      !contexteSaisi && (
                        <button className="btn btn--ghost btn--sm" disabled={!!enCours} onClick={() => setContexteSaisi({ ...brouillon.contexte })}>
                          <Pencil aria-hidden /> Modifier
                        </button>
                      )
                    }
                  >
                    {contexteSaisi ? (
                      <div className="stack">
                        <div className="contexte-saisie">
                          {CHAMPS_CONTEXTE.map(({ champ, label }) => {
                            const v = contexteSaisi[champ]
                            const numerique = champ === 'etage' || champ === 'annee_construction'
                            return (
                              <div key={champ} className="field">
                                <label htmlFor={`ctx-${champ}`}>{label}</label>
                                {numerique ? (
                                  <input
                                    id={`ctx-${champ}`}
                                    className="input input--sm"
                                    inputMode="numeric"
                                    value={v === null ? '' : String(v)}
                                    placeholder="à préciser"
                                    onChange={(e) => {
                                      const n = e.target.value.trim()
                                      setContexteSaisi({ ...contexteSaisi, [champ]: n === '' || Number.isNaN(Number(n)) ? null : Math.trunc(Number(n)) })
                                    }}
                                  />
                                ) : (
                                  <select
                                    id={`ctx-${champ}`}
                                    className="input input--sm"
                                    value={v === null ? '' : v ? 'oui' : 'non'}
                                    onChange={(e) =>
                                      setContexteSaisi({ ...contexteSaisi, [champ]: e.target.value === '' ? null : e.target.value === 'oui' })
                                    }
                                  >
                                    <option value="">à préciser</option>
                                    <option value="oui">oui</option>
                                    <option value="non">non</option>
                                  </select>
                                )}
                              </div>
                            )
                          })}
                        </div>
                        <p className="muted">Enregistré dans l'affaire. L'étage, l'accès, la zone ABF et la dépose décident des majorations de pose ; l'âge du logement et le local pro, de la TVA.</p>
                        <div className="form-ligne">
                          <button className="btn btn--ghost btn--sm" disabled={!!enCours} onClick={() => setContexteSaisi(null)}>
                            Annuler
                          </button>
                          <button className="btn btn--primary btn--sm" disabled={!!enCours} onClick={enregistrerContexte}>
                            {enCours === 'contexte' ? 'Recalcul…' : 'Enregistrer et recalculer'}
                          </button>
                        </div>
                      </div>
                    ) : (
                    <dl className="facts">
                      {CHAMPS_CONTEXTE.map(({ champ, label }) => (
                        <div key={champ} style={{ display: 'contents' }}>
                          <dt>{label}</dt>
                          <dd className={brouillon.contexte[champ] === null ? 'muted' : undefined}>
                            {libelleContexte(brouillon.contexte[champ])}
                            {brouillon.justifications[champ] && (
                              <small className="justif"> « {brouillon.justifications[champ]} »</small>
                            )}
                          </dd>
                        </div>
                      ))}
                    </dl>
                    )}
                  </Card>

                  {(brouillon.points_a_verifier.length > 0 || brouillon.a_chiffrer_plus_tard.length > 0) && (
                    <Card title="Points à vérifier" icon={<ListChecks aria-hidden />}>
                      <ul className="points">
                        {brouillon.points_a_verifier.map((p) => (
                          <li key={p}>{p}</li>
                        ))}
                        {brouillon.a_chiffrer_plus_tard.map((p) => (
                          <li key={p}>
                            <Badge plain>Plus tard</Badge> {p}
                          </li>
                        ))}
                      </ul>
                    </Card>
                  )}

                  {(brouillon.chiffrage || edition) && (
                    <Card
                      title="Devis proposé"
                      icon={<FileCheck2 aria-hidden />}
                      flush
                      action={
                        !edition && (
                          <div className="revue__actions">
                            <BoutonModifier brouillon={brouillon} onEdition={setEdition} disabled={!!enCours} />
                            <button className="btn btn--ghost btn--sm" disabled={!!enCours} onClick={relancer} title="Le copilote relit les notes ; vos modifications sont gardées">
                              <Wand2 aria-hidden /> {enCours === 'generer' ? 'Lecture…' : 'Relancer le copilote'}
                            </button>
                          </div>
                        )
                      }
                    >
                      <LignesDevis
                        brouillon={brouillon}
                        produits={produits.data ?? []}
                        verifies={verifies}
                        modifiees={modifiees}
                        onVerifier={(ref) => {
                          const v = new Set(verifies)
                          if (v.has(ref)) v.delete(ref)
                          else v.add(ref)
                          setVerifies(v)
                        }}
                        edition={edition}
                        onEdition={setEdition}
                        onEnregistrer={enregistrerLignes}
                        occupe={!!enCours}
                      />
                      {brouillon.chiffrage && !edition && (
                      <div className="revue__pied">
                        <dl className="sum">
                          <dt>Fourniture HT</dt>
                          <dd className="num">{formatEur(Number(brouillon.chiffrage.fourniture_ht))}</dd>
                          <dt>Pose HT</dt>
                          <dd className="num">{formatEur(Number(brouillon.chiffrage.pose_ht))}</dd>
                          <dt>Total HT</dt>
                          <dd className="num">{formatEur(Number(brouillon.chiffrage.total_ht))}</dd>
                          {!brouillon.tva_bloquee && (
                            <>
                              {brouillon.chiffrage.tva.map((t) => (
                                <div key={t.taux} style={{ display: 'contents' }}>
                                  <dt>TVA {formatNombre(Number(t.taux))} %</dt>
                                  <dd className="num">{formatEur(Number(t.montant))}</dd>
                                </div>
                              ))}
                              <dt className="sum__total">Total TTC</dt>
                              <dd className="sum__total num">{formatEur(Number(brouillon.chiffrage.total_ttc))}</dd>
                            </>
                          )}
                        </dl>
                        {brouillon.chiffrage.mentions_obligatoires.map((m) => (
                          <p key={m} className="muted">{m}</p>
                        ))}
                        <button className="btn btn--primary" disabled={!peutValider || !!enCours} onClick={valider}>
                          <FileCheck2 aria-hidden /> Valider et générer le PDF
                        </button>
                        {!peutValider && (
                          <p className="muted">
                            {brouillon.tva_bloquee
                              ? 'Répondez aux questions pour décider la TVA.'
                              : 'Cochez « Vérifié » sur chaque ligne pour valider.'}
                          </p>
                        )}
                      </div>
                      )}
                    </Card>
                  )}
                  {!brouillon.chiffrage && !edition && (
                    <Card title="Devis proposé" icon={<FileCheck2 aria-hidden />}>
                      <div className="stack">
                        <p className="muted">Aucun produit retenu. Ajoutez les lignes vous-même ou complétez les notes.</p>
                        <div>
                          <button className="btn btn--secondary btn--sm" disabled={!!enCours} onClick={() => setEdition([])}>
                            <Pencil aria-hidden /> Ajouter des lignes
                          </button>
                        </div>
                      </div>
                    </Card>
                  )}

                  <CopiloteDevis
                    brouillon={brouillon}
                    onAjouter={(texte) => {
                      const nouveau = [complement.trim(), texte].filter(Boolean).join('\n')
                      setComplement(nouveau)
                      calculer('generer', { complement: nouveau })
                    }}
                  />

                  <Card title="Sources">
                    <ul className="sources">
                      {brouillon.sources.map((s) => (
                        <li key={s}>
                          <Source rule={s.startsWith('Règle')}>{s}</Source>
                        </li>
                      ))}
                    </ul>
                  </Card>
                </>
              )}
            </div>
          </div>
        </>
      )}
    </>
  )
}
