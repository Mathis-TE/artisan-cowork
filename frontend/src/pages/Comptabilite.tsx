/**
 * Comptabilité (route /comptabilite) : flux mensuels, TVA et marge par chantier, à partir de l'export du cabinet
 * et des factures scannées. Import d'un nouvel export CSV.
 */
import { useRef, useState, type ChangeEvent } from 'react'
import { BarChart3, Percent, Table2, TrendingUp, Upload } from 'lucide-react'
import { Alert, Card, EtatChargement, Kpi, PageHeader, Source } from '../components/ui'
import { metier } from '../api/metier'
import { useApi } from '../api/useApi'
import type { MoisCompta } from '../data/types'
import { formatEur, formatEurRond, formatNombre } from '../lib/format'

const SERIES = [
  { key: 'facture', label: 'Facturé clients', color: 'var(--viz-1)' },
  { key: 'encaisse', label: 'Encaissé', color: 'var(--viz-2)' },
  { key: 'achats', label: 'Achats fournisseurs', color: 'var(--viz-3)' },
] as const

/** Graduation lisible (1, 2 ou 5 × 10ⁿ) proche de la valeur visée. */
function pasRond(vise: number): number {
  const puissance = 10 ** Math.floor(Math.log10(vise))
  const r = vise / puissance
  return puissance * (r > 5 ? 10 : r > 2 ? 5 : 2)
}

function GraphiqueMensuel({ compta }: { compta: MoisCompta[] }) {
  const [survol, setSurvol] = useState<number | null>(null)
  const W = 760
  const H = 260
  const pad = { t: 12, r: 8, b: 28, l: 48 }
  const plus = Math.max(1, ...compta.flatMap((m) => [m.facture, m.encaisse, m.achats]))
  const pas = pasRond(plus / 4)
  const max = Math.ceil(plus / pas) * pas
  const ticks = Array.from({ length: Math.round(max / pas) + 1 }, (_, i) => i * pas)
  const gw = (W - pad.l - pad.r) / compta.length
  const bw = Math.min(12, (gw - 12) / 3)
  const y = (v: number) => pad.t + (H - pad.t - pad.b) * (1 - v / max)

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Facturé, encaissé et achats par mois en 2026">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="var(--viz-grid)" />
            <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="chart__axis">
              {t / 1000} k€
            </text>
          </g>
        ))}
        {compta.map((m, i) => {
          const x0 = pad.l + i * gw + (gw - bw * 3 - 4) / 2
          return (
            <g key={m.mois} onMouseEnter={() => setSurvol(i)} onMouseLeave={() => setSurvol(null)}>
              <rect x={pad.l + i * gw} y={pad.t} width={gw} height={H - pad.t - pad.b} fill={survol === i ? 'var(--papier-100)' : 'transparent'} />
              {SERIES.map((s, j) => {
                const v = m[s.key]
                const top = y(v)
                const h = y(0) - top
                return h > 0 ? (
                  <path
                    key={s.key}
                    d={`M${x0 + j * (bw + 2)},${y(0)} v${-(h - 3)} q0,-3 3,-3 h${bw - 6} q3,0 3,3 v${h - 3} z`}
                    fill={s.color}
                  />
                ) : null
              })}
              <text x={pad.l + i * gw + gw / 2} y={H - 8} textAnchor="middle" className="chart__axis">
                {m.mois}
              </text>
            </g>
          )
        })}
      </svg>
      {survol !== null && (
        <div className="chart__tip" style={{ left: `${((pad.l + (survol + 0.5) * gw) / W) * 100}%` }}>
          <strong>{compta[survol].mois} 2026</strong>
          {SERIES.map((s) => (
            <span key={s.key}>
              <i style={{ background: s.color }} />
              {s.label}
              <b className="num">{formatEurRond(compta[survol][s.key])}</b>
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

/** Synthèse comptable et import de l'export du cabinet. */
export function Comptabilite() {
  const [vue, setVue] = useState<'graphique' | 'tableau'>('graphique')
  const synthese = useApi(metier.synthese)
  const [message, setMessage] = useState<{ ton: 'success' | 'danger'; texte: string } | null>(null)
  const champ = useRef<HTMLInputElement>(null)
  const s = synthese.data
  const compta = s?.serie_mensuelle ?? []
  const { facture_ht: facture = 0, encaisse_ht: encaisse = 0, achats_ht: achats = 0, reste_a_encaisser: reste = 0 } = s?.totaux ?? {}

  async function importer(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    try {
      const r = await metier.importerCsv(f)
      setMessage({ ton: 'success', texte: `${r.import.lignes_importees} écritures importées, ${r.import.doublons_ignores} déjà présentes.` })
      synthese.recharger()
    } catch (err) {
      setMessage({ ton: 'danger', texte: (err as Error).message })
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Comptabilité"
        title="Entrées et sorties d'argent"
        description="Export du cabinet comptable rapproché des heures de pose réelles : flux, TVA et marge par chantier."
        actions={
          <>
            <input ref={champ} type="file" accept=".csv,text/csv" hidden aria-label="Export CSV du cabinet" onChange={importer} />
            <button className="btn btn--primary" onClick={() => champ.current?.click()}>
              <Upload aria-hidden /> Importer l'export CSV
            </button>
          </>
        }
      />
      {message && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone={message.ton} title={message.ton === 'success' ? 'Import terminé' : 'Import refusé'}>{message.texte}</Alert>
        </div>
      )}
      <EtatChargement chargement={synthese.chargement && !s} erreur={synthese.erreur} recharger={synthese.recharger} />
      {s && (
        <>
          <div className="grid grid--kpi">
            <Kpi label="Facturé clients 2026 (HT)" value={formatEurRond(facture)} foot={<Source>journal VE</Source>} />
            <Kpi label="Encaissé" value={formatEurRond(encaisse)} foot={`${facture ? Math.round((encaisse / facture) * 100) : 0} % du facturé · journal BQ`} />
            <Kpi label="Achats fournisseurs (HT)" value={formatEurRond(achats)} foot={<Source>journal AC</Source>} />
            <Kpi label="Reste à encaisser" value={formatEurRond(reste)} foot={`${s.nb_mouvements} écritures en base`} />
          </div>

          <Card
            title="Flux mensuels 2026"
            icon={<BarChart3 aria-hidden />}
            action={
              <div className="tabs" role="tablist" aria-label="Affichage">
                <button role="tab" aria-selected={vue === 'graphique'} className={vue === 'graphique' ? 'tab active' : 'tab'} onClick={() => setVue('graphique')}>
                  <BarChart3 aria-hidden /> Graphique
                </button>
                <button role="tab" aria-selected={vue === 'tableau'} className={vue === 'tableau' ? 'tab active' : 'tab'} onClick={() => setVue('tableau')}>
                  <Table2 aria-hidden /> Tableau
                </button>
              </div>
            }
          >
            <div className="legend">
              {SERIES.map((x) => (
                <span key={x.key}>
                  <i style={{ background: x.color }} />
                  {x.label}
                </span>
              ))}
            </div>
            {vue === 'graphique' ? (
              <GraphiqueMensuel compta={compta} />
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Mois</th>
                      {SERIES.map((x) => (
                        <th key={x.key} className="right">{x.label}</th>
                      ))}
                      <th className="right">Solde (facturé − achats)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compta.map((m) => (
                      <tr key={m.mois}>
                        <td>{m.mois}</td>
                        <td className="right num">{formatEurRond(m.facture)}</td>
                        <td className="right num">{formatEurRond(m.encaisse)}</td>
                        <td className="right num">{formatEurRond(m.achats)}</td>
                        <td className="right num">{formatEurRond(m.facture - m.achats)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <div className="grid grid--1-1">
            <Card title="TVA" icon={<Percent aria-hidden />}>
              <dl className="facts">
                <dt>Collectée (ventes)</dt>
                <dd className="num">{formatEur(s.tva_collectee)}</dd>
                <dt>Déductible (achats)</dt>
                <dd className="num">{formatEur(s.tva_deductible)}</dd>
                <dt>Solde</dt>
                <dd className="num">
                  <strong>{formatEur(s.solde_tva)}</strong> {s.solde_tva >= 0 ? 'à reverser' : 'crédit de TVA'}
                </dd>
              </dl>
              <p className="muted">Ventes : taux moyen de 10 % (l’export du cabinet ne ventile pas la TVA).</p>
            </Card>
            <Card title="Marge réelle par client" icon={<TrendingUp aria-hidden />} flush>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Client</th>
                      <th className="right">CA HT</th>
                      <th className="right">Heures réelles</th>
                      <th className="right">Marge</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.marges_chantiers.map((m) => (
                      <tr key={m.client}>
                        <td>{m.client}</td>
                        <td className="right num">{formatEurRond(m.ca_facture_ht)}</td>
                        <td className="right num">
                          {formatNombre(m.heures_reelles)} h
                          {m.heures_prevues > 0 && <div className="muted">prévu {formatNombre(m.heures_prevues)} h</div>}
                        </td>
                        <td className="right num">
                          {formatEurRond(m.marge_reelle_ht)}
                          <div className={m.taux_marge_pct < 15 ? 'muted negatif' : 'muted'}>{formatNombre(m.taux_marge_pct)} %</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </>
      )}
    </>
  )
}
