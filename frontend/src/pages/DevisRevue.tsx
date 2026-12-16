import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, CircleHelp, FileCheck2, ListChecks, NotebookPen, RefreshCw, Wand2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader, Source, Tva } from '../components/ui'
import { CopiloteDevis } from '../components/CopiloteDevis'
import {
  affaires as api,
  CHAMPS_CONTEXTE,
  devisAssiste,
  libelleContexte,
  ORIGINES,
  type Brouillon,
  type Contexte,
} from '../api/affaires'
import { useApi } from '../api/useApi'
import { formatEur, formatNombre } from '../lib/format'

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

  const a = affaire.data
  const notesIds = choisies ?? a?.notes.map((n) => n.id) ?? []

  useEffect(() => {
    document.title = a ? `Devis assisté · ${a.client_nom}` : 'Devis assisté'
  }, [a])

  async function calculer(libelle: string, reutiliser: boolean, texteComplement = complement) {
    setEnCours(libelle)
    setErreur(null)
    try {
      const b = await devisAssiste.brouillon(
        id,
        notesIds,
        texteComplement,
        Object.keys(reponses).length ? reponses : undefined,
        reutiliser ? brouillon?.extraction : undefined,
      )
      setBrouillon(b)
      setReponses({})
      setVerifies(new Set()) // toute régénération demande une nouvelle vérification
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
                  onClick={() => calculer('generer', false)}
                >
                  <Wand2 aria-hidden /> {enCours === 'generer' ? 'Lecture des notes…' : brouillon ? 'Régénérer le devis' : 'Générer le devis'}
                </button>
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
                          onClick={() => calculer('recalculer', true)}
                        >
                          <RefreshCw aria-hidden /> Recalculer
                        </button>
                      </div>
                    </Card>
                  )}

                  <Card title="Chantier" icon={<BookOpen aria-hidden />}>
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

                  {brouillon.chiffrage && (
                    <Card title="Devis proposé" icon={<FileCheck2 aria-hidden />} flush action={<Source>POST /api/affaires/{id}/brouillon-devis</Source>}>
                      <div className="table-wrap">
                        <table className="table">
                          <thead>
                            <tr>
                              <th>Produit</th>
                              <th className="right">Qté</th>
                              <th className="right">PU HT</th>
                              <th className="right">Fourniture</th>
                              <th className="right">Pose</th>
                              <th>TVA</th>
                              <th>Tiré de la note</th>
                              <th>Vérifié</th>
                            </tr>
                          </thead>
                          <tbody>
                            {brouillon.chiffrage.lignes.map((l) => {
                              const ex = brouillon.extraction.lignes.find((x) => x.ref === l.ref_produit)
                              return (
                                <tr key={l.ref_produit}>
                                  <td>
                                    {l.designation}
                                    <div className="muted">
                                      {l.ref_produit}
                                      {l.majorations.length > 0 && ` · ${l.majorations.join(', ')}`}
                                    </div>
                                  </td>
                                  <td className="right num">{l.quantite}</td>
                                  <td className="right num">{formatEur(Number(l.pu_vente_ht))}</td>
                                  <td className="right num">{formatEur(Number(l.total_fourniture_ht))}</td>
                                  <td className="right num">
                                    {formatEur(Number(l.total_pose_ht))}
                                    <div className="muted">{formatNombre(Number(l.heures_pose))} h</div>
                                  </td>
                                  <td>
                                    {brouillon.tva_bloquee ? (
                                      <Badge tone="warning">à confirmer</Badge>
                                    ) : (
                                      <>
                                        <Tva taux={Number(l.taux_tva)} />
                                        <div className="muted" title={l.explication_tva}>{l.code_regle_tva}</div>
                                      </>
                                    )}
                                  </td>
                                  <td className="justif">
                                    {ex && `« ${ex.justification} »`}
                                    {ex?.doute && <div className="muted">{ex.doute}</div>}
                                  </td>
                                  <td>
                                    <label className="check">
                                      <input
                                        type="checkbox"
                                        aria-label={`Vérifié : ${l.designation}`}
                                        checked={verifies.has(l.ref_produit)}
                                        onChange={() => {
                                          const v = new Set(verifies)
                                          if (v.has(l.ref_produit)) v.delete(l.ref_produit)
                                          else v.add(l.ref_produit)
                                          setVerifies(v)
                                        }}
                                      />
                                    </label>
                                  </td>
                                </tr>
                              )
                            })}
                          </tbody>
                        </table>
                      </div>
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
                    </Card>
                  )}

                  <CopiloteDevis
                    brouillon={brouillon}
                    onAjouter={(texte) => {
                      const nouveau = [complement.trim(), texte].filter(Boolean).join('\n')
                      setComplement(nouveau)
                      calculer('generer', false, nouveau)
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
