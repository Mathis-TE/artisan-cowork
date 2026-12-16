import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Check,
  ClipboardList,
  FileDown,
  NotebookPen,
  Pencil,
  ScanSearch,
  ScrollText,
  ShieldCheck,
  Wrench,
} from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, Origine, PageHeader, Source, Tva } from '../components/ui'
import { api, type DevisEnregistre, type PreDevisDemande } from '../api/client'
import { useApi } from '../api/useApi'
import { formatEur, formatNombre } from '../lib/format'

const NOTE = `visite Gaudin 14/10
salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok
cuisine fenetre 2v pvc blanc 115x125 env.
maison 1978 -> tva réduite normalement
3 VR élec, motorisation somfy demandée
attention accès jardin étroit, prévoir 2 pers`

/** Ce que le copilote a extrait de la note (l'extraction par IA viendra plus tard). */
const EXTRAIT: Record<string, string> = {
  'KL-BAIE-ALU-02': 'baie 240 alu RAL 7016',
  'PVC-FEN-CONF-04': 'fenetre 2v pvc blanc 115x125',
  'VR-ELEC-SOMFY-09': '3 VR élec, motorisation somfy',
}

const MAJ_DEPOSE = 'MAJ-CHNT-DEPOSE-07'
const MAJ_ACCES = 'MAJ-CHNT-ACCES-08'

const ETAPES = ['Note chargée', 'Extraction', 'Chiffrage', 'Validation Bruno']

const controles = [
  { id: 'prix', label: 'Prix et quantités vérifiés' },
  { id: 'tva', label: 'Taux de TVA et règles RGE vérifiés' },
  { id: 'attest', label: 'Attestation TVA réduite à demander au client' },
]

export function PreDevis() {
  const [depose, setDepose] = useState(true)
  const [acces, setAcces] = useState(false)
  const [coches, setCoches] = useState<Record<string, boolean>>({})
  const [devis, setDevis] = useState<DevisEnregistre | null>(null)
  const [envoi, setEnvoi] = useState(false)
  const [erreurEnvoi, setErreurEnvoi] = useState<string | null>(null)

  const demande: PreDevisDemande = {
    lignes: [
      { ref_produit: 'KL-BAIE-ALU-02', quantite: 1, majorations: depose ? [MAJ_DEPOSE] : [] },
      { ref_produit: 'PVC-FEN-CONF-04', quantite: 1 },
      { ref_produit: 'VR-ELEC-SOMFY-09', quantite: 3 },
    ],
    majorations_chantier: acces ? [MAJ_ACCES] : [],
    logement_plus_2ans: true,
    local_pro: false,
  }

  const calcul = useApi(() => api.calculerPreDevis(demande), [depose, acces])
  const t = calcul.data

  const toutCoche = controles.every((c) => coches[c.id])
  const valide = devis?.valide ?? false
  const etape = valide ? 4 : 3

  async function valider() {
    setEnvoi(true)
    setErreurEnvoi(null)
    try {
      const cree = await api.creerDevis(
        'M. et Mme Gaudin',
        '', // ville absente de la note : à confirmer par Bruno
        'Baie coulissante alu, fenêtre PVC 2 vantaux, 3 volets roulants motorisés',
        demande,
      )
      setDevis(await api.validerDevis(cree.numero))
    } catch (e) {
      setErreurEnvoi((e as Error).message)
    } finally {
      setEnvoi(false)
    }
  }

  return (
    <>
      <PageHeader
        eyebrow={devis ? `Devis · ${devis.numero}` : 'Pré-devis · note_01'}
        title="M. et Mme Gaudin"
        description="Chiffré par le moteur du backend à partir de note_01.txt. Chaque montant cite sa règle ou sa source : rien ne part chez le client sans votre validation."
        actions={
          <>
            {devis ? (
              <Link to={`/pre-devis/${encodeURIComponent(devis.numero)}`} className="btn btn--secondary">
                <Pencil aria-hidden /> Modifier
              </Link>
            ) : (
              <button className="btn btn--secondary" disabled title="Enregistrez le devis pour le modifier">
                <Pencil aria-hidden /> Modifier
              </button>
            )}
            {devis ? (
              <Link to={`/devis/${encodeURIComponent(devis.numero)}`} className="btn btn--primary">
                <FileDown aria-hidden /> Voir le devis / PDF
              </Link>
            ) : (
              <button className="btn btn--primary" disabled title="Validez et enregistrez le devis pour générer le document">
                <FileDown aria-hidden /> Voir le devis / PDF
              </button>
            )}
          </>
        }
      />

      <ol className="stepper" aria-label="Avancement">
        {ETAPES.map((e, i) => (
          <li key={e} className={i < etape ? 'done' : i === etape ? 'current' : ''}>
            <span className="stepper__dot">{i < etape ? <Check aria-hidden /> : i + 1}</span>
            {e}
          </li>
        ))}
      </ol>

      <div className="grid grid--devis">
        <div className="stack">
          <Card title="Note de chantier" icon={<NotebookPen aria-hidden />} action={<Source>note_01.txt</Source>}>
            <pre className="note-paper">{NOTE}</pre>
          </Card>

          <Card title="Ce que le copilote a compris" icon={<ScanSearch aria-hidden />} flush action={<Origine api={false} />}>
            <dl className="facts">
              <dt>Client</dt>
              <dd>M. et Mme Gaudin</dd>
              <dt>Bien</dt>
              <dd>Maison 1978 · logement &gt; 2 ans</dd>
              <dt>Ville</dt>
              <dd>
                <Badge tone="warning" plain>À confirmer</Badge>
              </dd>
              <dt>Ouvrages</dt>
              <dd>1 baie alu, 1 fenêtre PVC, 3 volets roulants motorisés</dd>
              <dt>Contraintes</dt>
              <dd>Dépose ancien bois · accès jardin étroit (2 poseurs)</dd>
            </dl>
            <div style={{ padding: '0 var(--space-5) var(--space-5)' }} className="stack">
              <Alert tone="warning" title="Dimensions de la baie à confirmer">
                Note : « 240 » · catalogue KL-BAIE-ALU-02 : 215 × 210 cm.
              </Alert>
            </div>
          </Card>
        </div>

        <div className="stack">
          <Card
            title="Chiffrage proposé"
            icon={<ClipboardList aria-hidden />}
            flush
            action={
              <div className="row">
                <Origine api />
                <Source>POST /api/pre-devis/calculer</Source>
              </div>
            }
          >
            <EtatChargement chargement={calcul.chargement && !t} erreur={calcul.erreur} recharger={calcul.recharger} />
            {t && (
              <div className="table-wrap" style={{ opacity: calcul.chargement ? 0.5 : 1, transition: 'opacity 150ms' }}>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Qté</th>
                      <th>Désignation</th>
                      <th className="right">PU HT</th>
                      <th className="right">Total HT</th>
                      <th>TVA</th>
                    </tr>
                  </thead>
                  <tbody>
                    {t.lignes.map((l) => (
                      <tr key={l.ref}>
                        <td className="num">{l.quantite}</td>
                        <td>
                          <strong>{l.designation}</strong>
                          <div className="row" style={{ marginTop: 4 }}>
                            <Source>{l.ref}</Source>
                            <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>{l.source}</span>
                          </div>
                          {EXTRAIT[l.ref] && (
                            <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                              Note : « {EXTRAIT[l.ref]} »
                            </div>
                          )}
                        </td>
                        <td className="right num">{formatEur(l.puVenteHt)}</td>
                        <td className="right num">{formatEur(l.totalFournitureHt)}</td>
                        <td>
                          <div className="stack" style={{ gap: 4 }} title={l.explicationTva}>
                            <Tva taux={l.tva} />
                            <Source rule>{l.regleTva}</Source>
                          </div>
                        </td>
                      </tr>
                    ))}
                    <tr className="row-pose">
                      <td className="num">1</td>
                      <td>
                        <strong>Pose et dépose</strong>
                        <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                          {formatNombre(t.heures)} h de pose, majorations comprises
                        </div>
                      </td>
                      <td className="right num">—</td>
                      <td className="right num">{formatEur(t.poseHt)}</td>
                      <td />
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <div className="grid grid--1-1">
            <Card title="Majorations de pose" icon={<Wrench aria-hidden />}>
              <div className="stack">
                <label className="check">
                  <input type="checkbox" checked={depose} disabled={!!devis} onChange={(e) => setDepose(e.target.checked)} />
                  <span>
                    Dépose totale ancien dormant bois (baie) <strong>+25 %</strong>
                    <br />
                    <Source rule>{MAJ_DEPOSE}</Source>
                  </span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={acces} disabled={!!devis} onChange={(e) => setAcces(e.target.checked)} />
                  <span>
                    Accès jardin étroit, manutention à 2 <strong>+15 %</strong>
                    <br />
                    <Source rule>{MAJ_ACCES}</Source> <Badge tone="warning" plain>Suggestion</Badge>
                  </span>
                </label>
              </div>
            </Card>

            <Card title="Totaux" className="totals">
              {t ? (
                <dl className="sum">
                  <dt>Fournitures HT</dt>
                  <dd className="num">{formatEur(t.fournitureHt)}</dd>
                  <dt>Pose et dépose HT</dt>
                  <dd className="num">{formatEur(t.poseHt)}</dd>
                  <dt>Total HT</dt>
                  <dd className="num">{formatEur(t.totalHt)}</dd>
                  {t.tva.map((v) => (
                    <Fragment key={v.taux}>
                      <dt>TVA {formatNombre(v.taux)} %</dt>
                      <dd className="num">{formatEur(v.montant)}</dd>
                    </Fragment>
                  ))}
                  <dt className="sum__total">Total TTC</dt>
                  <dd className="sum__total num">{formatEur(t.totalTtc)}</dd>
                </dl>
              ) : (
                <div className="empty">—</div>
              )}
            </Card>
          </div>

          {t?.alertes.map((a) => (
            <Alert key={a} tone="warning" title="Accord fournisseur">
              {a}
            </Alert>
          ))}

          {t && t.mentions.length > 0 && (
            <Card title="Mentions obligatoires du devis" icon={<ScrollText aria-hidden />}>
              <ul className="mentions">
                {t.mentions.map((m) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            </Card>
          )}

          <section className={valide ? 'card guard guard--ok' : 'card guard'}>
            <div className="guard__head">
              <ShieldCheck aria-hidden />
              <div>
                <h3>{valide ? `Devis ${devis!.numero} validé par Bruno` : 'Validation humaine obligatoire'}</h3>
                <p className="muted">
                  {valide ? (
                    <>
                      Enregistré en base au statut « Brouillon », validé ({formatEur(devis!.totalTtc)} TTC). Il apparaît dans la{' '}
                      <Link to="/pre-devis">liste des devis</Link> ·{' '}
                      <Link to={`/devis/${encodeURIComponent(devis!.numero)}`}>ouvrir le document client</Link>.
                    </>
                  ) : (
                    'Cochez chaque contrôle pour enregistrer et valider le devis.'
                  )}
                </p>
              </div>
            </div>
            {!valide && (
              <div className="guard__body">
                {controles.map((c) => (
                  <label key={c.id} className="check">
                    <input
                      type="checkbox"
                      checked={!!coches[c.id]}
                      onChange={(e) => setCoches({ ...coches, [c.id]: e.target.checked })}
                    />
                    {c.label}
                  </label>
                ))}
                {erreurEnvoi && <Alert tone="danger" title="Enregistrement impossible">{erreurEnvoi}</Alert>}
                <button className="btn btn--primary" disabled={!toutCoche || !t || envoi} onClick={valider}>
                  <Check aria-hidden /> {envoi ? 'Enregistrement…' : 'Valider et enregistrer le devis'}
                </button>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  )
}
