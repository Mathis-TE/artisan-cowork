import { useState } from 'react'
import { BarChart3, ReceiptText, Table2, Upload } from 'lucide-react'
import { Badge, Card, Kpi, Origine, PageHeader, Source } from '../components/ui'
import { compta, factures } from '../data/demo'
import { formatDate, formatEur, formatEurRond, formatNombre } from '../lib/format'
import { statutPaiement } from '../lib/labels'

const SERIES = [
  { key: 'facture', label: 'Facturé clients', color: 'var(--viz-1)' },
  { key: 'encaisse', label: 'Encaissé', color: 'var(--viz-2)' },
  { key: 'achats', label: 'Achats fournisseurs', color: 'var(--viz-3)' },
] as const

const somme = (k: (typeof SERIES)[number]['key']) => compta.reduce((s, m) => s + m[k], 0)

function GraphiqueMensuel() {
  const [survol, setSurvol] = useState<number | null>(null)
  const W = 760
  const H = 260
  const pad = { t: 12, r: 8, b: 28, l: 48 }
  const max = 80_000
  const ticks = [0, 20_000, 40_000, 60_000, 80_000]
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

export function Comptabilite() {
  const [vue, setVue] = useState<'graphique' | 'tableau'>('graphique')
  const facture = somme('facture')
  const encaisse = somme('encaisse')
  const achats = somme('achats')

  return (
    <>
      <PageHeader
        eyebrow="Comptabilité"
        title="Entrées et sorties d'argent"
        description="Rapprochement de l'export du cabinet comptable, des devis signés et des factures fournisseurs scannées."
        actions={
          <>
            <button className="btn btn--secondary">
              <Upload aria-hidden /> Importer l'export CSV
            </button>
            <button className="btn btn--primary">
              <Upload aria-hidden /> Scanner une facture
            </button>
          </>
        }
      />

      <div className="grid grid--kpi">
        <Kpi label="Facturé clients 2026 (HT)" value={formatEurRond(facture)} foot={<Source>journal VE</Source>} />
        <Kpi label="Encaissé" value={formatEurRond(encaisse)} foot={`${Math.round((encaisse / facture) * 100)} % du facturé · journal BQ`} />
        <Kpi label="Achats fournisseurs (HT)" value={formatEurRond(achats)} foot={<Source>journal AC</Source>} />
        <Kpi label="Reste à encaisser" value={formatEurRond(facture - encaisse)} foot="Facturé − encaissé" />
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
          {SERIES.map((s) => (
            <span key={s.key}>
              <i style={{ background: s.color }} />
              {s.label}
            </span>
          ))}
          <Source>export_compta_2026_cabinet.csv</Source>
        </div>
        {vue === 'graphique' ? (
          <GraphiqueMensuel />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Mois</th>
                  {SERIES.map((s) => (
                    <th key={s.key} className="right">{s.label}</th>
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

      <Card
        title="Factures fournisseurs scannées"
        icon={<ReceiptText aria-hidden />}
        flush
        action={
          <div className="row">
            <Origine api={false} />
            <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>Transcrites depuis les scans</span>
          </div>
        }
      >
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>N°</th>
                <th>Fournisseur</th>
                <th>Date</th>
                <th className="right">Total HT</th>
                <th>Mention lue</th>
                <th>Règlement</th>
                <th title="Somme des lignes égale au total HT imprimé">Calcul</th>
                <th className="right" title="Plus grand écart de prix unitaire par rapport aux « tarifs perso » de Bruno">Écart tarif</th>
                <th>Compta</th>
              </tr>
            </thead>
            <tbody>
              {factures.map((f) => (
                <tr key={f.numero}>
                  <td>
                    <span className="mono">{f.numero}</span>
                    <div style={{ marginTop: 4 }} title={f.scan}>
                      <Source>{f.scan.replace(/^scan_/, '').replace(/\.jpg$/, '')}</Source>
                    </div>
                  </td>
                  <td>
                    <strong>{f.fournisseur}</strong>
                  </td>
                  <td className="num">{formatDate(f.date)}</td>
                  <td className="right num">{formatEur(f.totalHt)}</td>
                  <td>{f.mention ? <span className="handwritten">« {f.mention} »</span> : <span className="muted">—</span>}</td>
                  <td>
                    <Badge tone={statutPaiement[f.statut].tone}>{statutPaiement[f.statut].label}</Badge>
                  </td>
                  <td>
                    {f.calculJuste ? <Badge tone="success" plain>Juste</Badge> : <Badge tone="danger" plain>Erreur</Badge>}
                  </td>
                  <td className="right num">
                    {f.ecartTarifMaxPct === null ? '—' : `${f.ecartTarifMaxPct > 0 ? '+' : ''}${formatNombre(f.ecartTarifMaxPct)} %`}
                  </td>
                  <td>
                    {f.dansCompta ? <Badge tone="success" plain>Trouvée</Badge> : <Badge tone="warning" plain>Absente</Badge>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  )
}
