import { Fragment, useMemo, useState } from 'react'
import {
  Check,
  ClipboardList,
  FileDown,
  NotebookPen,
  Pencil,
  ScanSearch,
  ShieldCheck,
  Wrench,
} from 'lucide-react'
import { Alert, Badge, Card, PageHeader, Source, Tva } from '../components/ui'
import { produits } from '../data/mock'
import { calculerLigne, MAJ_ACCES, MAJ_DEPOSE, totaux, type LigneDevis } from '../lib/calculMaquette'
import { formatEur, formatNombre } from '../lib/format'

const p = (ref: string) => produits.find((x) => x.ref === ref)!

const NOTE = `visite Gaudin 14/10
salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok
cuisine fenetre 2v pvc blanc 115x125 env.
maison 1978 -> tva réduite normalement
3 VR élec, motorisation somfy demandée
attention accès jardin étroit, prévoir 2 pers`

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
  const [valide, setValide] = useState(false)

  const lignes = useMemo(() => {
    const commun = acces ? [MAJ_ACCES] : []
    const base: LigneDevis[] = [
      { produit: p('KL-BAIE-ALU-02'), quantite: 1, designationNote: 'baie 240 alu RAL 7016', majorations: [...(depose ? [MAJ_DEPOSE] : []), ...commun], tva: 5.5, regleTva: 'RGE-BAIE-02' },
      { produit: p('PVC-FEN-CONF-04'), quantite: 1, designationNote: 'fenetre 2v pvc blanc 115x125', majorations: commun, tva: 5.5, regleTva: 'RGE-FEN-01' },
      { produit: p('VR-ELEC-SOMFY-09'), quantite: 3, designationNote: '3 VR élec, motorisation somfy', majorations: commun, tva: 5.5, regleTva: 'RGE-VOLET-04' },
    ]
    return base.map(calculerLigne)
  }, [depose, acces])

  const t = totaux(lignes)
  const toutCoche = controles.every((c) => coches[c.id])
  const etape = valide ? 4 : 3

  return (
    <>
      <PageHeader
        eyebrow="Pré-devis · D2026-104"
        title="M. et Mme Gaudin"
        description="Généré depuis note_01.txt. Chaque montant cite sa règle ou sa source : rien ne part chez le client sans votre validation."
        actions={
          <>
            <button className="btn btn--secondary">
              <Pencil aria-hidden /> Modifier
            </button>
            <button className="btn btn--primary" disabled={!valide}>
              <FileDown aria-hidden /> Télécharger le PDF
            </button>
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

          <Card title="Ce que le copilote a compris" icon={<ScanSearch aria-hidden />} flush>
            <dl className="facts">
              <dt>Client</dt>
              <dd>M. et Mme Gaudin</dd>
              <dt>Bien</dt>
              <dd>
                Maison 1978 · logement &gt; 2 ans
              </dd>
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
          <Card title="Chiffrage proposé" icon={<ClipboardList aria-hidden />} flush>
            <div className="table-wrap">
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
                  {lignes.map((l) => (
                    <tr key={l.produit.ref}>
                      <td className="num">{l.quantite}</td>
                      <td>
                        <strong>{l.produit.designation}</strong>
                        <div className="row" style={{ marginTop: 4 }}>
                          <Source>{l.produit.ref}</Source>
                          <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                            achat {formatEur(l.produit.prixAchatHt)} × coef {formatNombre(l.produit.coefMarge)}
                          </span>
                        </div>
                        <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                          Note : « {l.designationNote} »
                        </div>
                      </td>
                      <td className="right num">{formatEur(l.puVenteHt)}</td>
                      <td className="right num">{formatEur(l.totalFournitureHt)}</td>
                      <td>
                        <div className="stack" style={{ gap: 4 }}>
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
                        {formatNombre(t.heures)} h × 55,00 € (base{' '}
                        {formatNombre(lignes.reduce((s, l) => s + l.heuresBase, 0))} h + majorations)
                      </div>
                    </td>
                    <td className="right num">—</td>
                    <td className="right num">{formatEur(t.poseHt)}</td>
                    <td>
                      <Tva taux={5.5} />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Card>

          <div className="grid grid--1-1">
            <Card title="Majorations de pose" icon={<Wrench aria-hidden />}>
              <div className="stack">
                <label className="check">
                  <input type="checkbox" checked={depose} onChange={(e) => setDepose(e.target.checked)} />
                  <span>
                    Dépose totale ancien dormant bois (baie) <strong>+25 %</strong>
                    <br />
                    <Source rule>{MAJ_DEPOSE.code}</Source>
                  </span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={acces} onChange={(e) => setAcces(e.target.checked)} />
                  <span>
                    Accès jardin étroit, manutention à 2 <strong>+15 %</strong>
                    <br />
                    <Source rule>{MAJ_ACCES.code}</Source> <Badge tone="warning" plain>Suggestion</Badge>
                  </span>
                </label>
              </div>
            </Card>

            <Card title="Totaux" className="totals">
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
            </Card>
          </div>

          <Alert tone="info" title="Accord K-Line actif, remise de 8 % sur le prix d'achat">
            Le prix de vente reste calculé sur le tarif brut : la remise améliore votre marge. Attention, l'accord expire le
            31/12/2026.
          </Alert>

          <section className={valide ? 'card guard guard--ok' : 'card guard'}>
            <div className="guard__head">
              <ShieldCheck aria-hidden />
              <div>
                <h3>{valide ? 'Pré-devis validé par Bruno' : 'Validation humaine obligatoire'}</h3>
                <p className="muted">
                  {valide
                    ? 'Le devis D2026-104 passe au statut « Brouillon » et le PDF est prêt.'
                    : 'Cochez chaque contrôle pour débloquer la génération du PDF.'}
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
                <button className="btn btn--primary" disabled={!toutCoche} onClick={() => setValide(true)}>
                  <Check aria-hidden /> Valider et générer le PDF
                </button>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  )
}
