import { useRef, useState, type ChangeEvent } from 'react'
import { BarChart3, Percent, ReceiptText, Table2, TrendingUp, Upload } from 'lucide-react'
import { Alert, Badge, Card, Kpi, Origine, PageHeader, Source } from '../components/ui'
import { api, type FactureFournisseurApi } from '../api/client'
import { useApi } from '../api/useApi'
import { compta as comptaDemo, factures as facturesDemo } from '../data/demo'
import type { MoisCompta, StatutPaiement } from '../data/types'
import { formatDate, formatEur, formatEurRond, formatNombre } from '../lib/format'
import { statutPaiement } from '../lib/labels'

const SERIES = [
  { key: 'facture', label: 'Facturé clients', color: 'var(--viz-1)' },
  { key: 'encaisse', label: 'Encaissé', color: 'var(--viz-2)' },
  { key: 'achats', label: 'Achats fournisseurs', color: 'var(--viz-3)' },
] as const

interface FactureAffichee {
  numero: string
  fournisseur: string
  scan: string
  date: string | null
  totalHt: number
  totalTtc: number
  statut: StatutPaiement
  mention: string | null
  calculJuste: boolean
  ecartTarifMaxPct: number | null
  dansCompta: boolean
}

function versFactureAffichee(f: FactureFournisseurApi): FactureAffichee {
  const brutScan = f.chemin_scan ? f.chemin_scan.split('/').pop() ?? f.chemin_scan : f.numero_facture
  return {
    numero: f.numero_facture,
    fournisseur: f.fournisseur_nom,
    scan: brutScan,
    date: f.date_facture,
    totalHt: f.total_ht,
    totalTtc: f.total_ttc,
    statut: f.statut_paiement in statutPaiement ? f.statut_paiement : 'non_indique',
    mention: f.mention_manuscrite || null,
    calculJuste: f.calcul_juste,
    ecartTarifMaxPct: f.ecart_accord_pct,
    dansCompta: f.dans_compta,
  }
}

function GraphiqueMensuel({ donnees }: { donnees: MoisCompta[] }) {
  const [survol, setSurvol] = useState<number | null>(null)
  const W = 760
  const H = 260
  const pad = { t: 12, r: 8, b: 28, l: 48 }
  const pic = donnees.reduce((m, d) => Math.max(m, d.facture, d.encaisse, d.achats), 0)
  const max = Math.max(80_000, Math.ceil(pic / 20_000) * 20_000)
  const pas = max / 4
  const ticks = [0, pas, pas * 2, pas * 3, max]
  const nbMois = Math.max(1, donnees.length)
  const gw = (W - pad.l - pad.r) / nbMois
  const bw = Math.min(12, (gw - 12) / 3)
  const y = (v: number) => pad.t + (H - pad.t - pad.b) * (1 - v / max)

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Facturé, encaissé et achats par mois en 2026">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="var(--viz-grid)" />
            <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="chart__axis">
              {Math.round(t / 1000)} k€
            </text>
          </g>
        ))}
        {donnees.map((m, i) => {
          const x0 = pad.l + i * gw + (gw - bw * 3 - 4) / 2
          return (
            <g key={m.mois} onMouseEnter={() => setSurvol(i)} onMouseLeave={() => setSurvol(null)}>
              <rect
                x={pad.l + i * gw}
                y={pad.t}
                width={gw}
                height={H - pad.t - pad.b}
                fill={survol === i ? 'var(--papier-100)' : 'transparent'}
              />
              {SERIES.map((s, j) => {
                const v = m[s.key]
                const top = y(v)
                const h = y(0) - top
                return h > 3 ? (
                  <path
                    key={s.key}
                    d={`M${x0 + j * (bw + 2)},${y(0)} v${-(h - 3)} q0,-3 3,-3 h${bw - 6} q3,0 3,3 v${h - 3} z`}
                    fill={s.color}
                  />
                ) : h > 0 ? (
                  <rect key={s.key} x={x0 + j * (bw + 2)} y={top} width={bw} height={h} fill={s.color} />
                ) : null
              })}
              <text x={pad.l + i * gw + gw / 2} y={H - 8} textAnchor="middle" className="chart__axis">
                {m.mois}
              </text>
            </g>
          )
        })}
      </svg>
      {survol !== null && donnees[survol] && (
        <div className="chart__tip" style={{ left: `${((pad.l + (survol + 0.5) * gw) / W) * 100}%` }}>
          <strong>{donnees[survol].mois} 2026</strong>
          {SERIES.map((s) => (
            <span key={s.key}>
              <i style={{ background: s.color }} />
              {s.label}
              <b className="num">{formatEurRond(donnees[survol][s.key])}</b>
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

export function Comptabilite() {
  const [vue, setVue] = useState<'graphique' | 'tableau'>('graphique')
  const [importEnCours, setImportEnCours] = useState<'csv' | 'scan' | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'danger'; titre: string; message: string } | null>(null)

  const csvInputRef = useRef<HTMLInputElement>(null)
  const scanInputRef = useRef<HTMLInputElement>(null)

  const syntheseReq = useApi(api.comptabiliteSynthese)
  const facturesReq = useApi(api.facturesFournisseurs)

  const syntheseLive = syntheseReq.data !== null
  const facturesLive = facturesReq.data !== null

  const serie: MoisCompta[] = syntheseLive
    ? syntheseReq.data!.serie_mensuelle
    : comptaDemo

  const facture = syntheseLive
    ? syntheseReq.data!.totaux.facture_ht
    : comptaDemo.reduce((s, m) => s + m.facture, 0)
  const encaisse = syntheseLive
    ? syntheseReq.data!.totaux.encaisse_ht
    : comptaDemo.reduce((s, m) => s + m.encaisse, 0)
  const achats = syntheseLive
    ? syntheseReq.data!.totaux.achats_ht
    : comptaDemo.reduce((s, m) => s + m.achats, 0)
  const resteAEncaisser = syntheseLive
    ? syntheseReq.data!.totaux.reste_a_encaisser
    : Math.max(0, facture - encaisse)
  const pctEncaisse = facture > 0 ? Math.round((encaisse / facture) * 100) : 0

  const tvaCollectee = syntheseLive ? syntheseReq.data!.tva_collectee : Math.round(facture * 0.1 * 100) / 100
  const tvaDeductible = syntheseLive ? syntheseReq.data!.tva_deductible : Math.round(achats * 0.2 * 100) / 100
  const soldeTva = syntheseLive ? syntheseReq.data!.solde_tva : Math.round((tvaCollectee - tvaDeductible) * 100) / 100
  const margesChantiers = syntheseLive ? syntheseReq.data!.marges_chantiers : []

  const listeFactures: FactureAffichee[] = facturesLive
    ? facturesReq.data!.map(versFactureAffichee)
    : facturesDemo

  async function gererImportCsv(e: ChangeEvent<HTMLInputElement>) {
    const fichier = e.target.files?.[0]
    e.target.value = ''
    if (!fichier) return
    setImportEnCours('csv')
    setFeedback(null)
    try {
      const res = await api.importerCsvCompta(fichier)
      const ajouts = res.import.lignes_importees ?? 0
      const doublons = res.import.doublons_ignores ?? 0
      setFeedback({
        tone: 'success',
        titre: `Export comptable « ${res.fichier} » importé`,
        message: `${ajouts} nouvelle${ajouts > 1 ? 's' : ''} écriture${ajouts > 1 ? 's' : ''} intégrée${ajouts > 1 ? 's' : ''} (${doublons} doublon${doublons > 1 ? 's' : ''} ignoré${doublons > 1 ? 's' : ''}).`,
      })
      syntheseReq.recharger()
      facturesReq.recharger()
    } catch (err) {
      setFeedback({
        tone: 'danger',
        titre: "Impossible d'importer le CSV",
        message: (err as Error).message,
      })
    } finally {
      setImportEnCours(null)
    }
  }

  async function gererScanFacture(e: ChangeEvent<HTMLInputElement>) {
    const fichier = e.target.files?.[0]
    e.target.value = ''
    if (!fichier) return
    setImportEnCours('scan')
    setFeedback(null)
    try {
      const res = await api.scannerFacture(fichier)
      setFeedback({
        tone: 'success',
        titre: `Facture ${res.numero_facture} (${res.fournisseur_nom}) extraite`,
        message: `Total ${formatEur(res.total_ht)} HT (${formatEur(res.total_ttc)} TTC)${res.methode_extraction ? ` · extraction ${res.methode_extraction}` : ''}.`,
      })
      facturesReq.recharger()
      syntheseReq.recharger()
    } catch (err) {
      setFeedback({
        tone: 'danger',
        titre: 'Impossible de scanner la facture',
        message: (err as Error).message,
      })
    } finally {
      setImportEnCours(null)
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Comptabilité"
        title="Entrées et sorties d'argent"
        description="Rapprochement de l'export du cabinet comptable, des devis signés et des factures fournisseurs scannées."
        actions={
          <>
            <input
              ref={csvInputRef}
              type="file"
              accept=".csv,text/csv"
              style={{ display: 'none' }}
              onChange={gererImportCsv}
            />
            <input
              ref={scanInputRef}
              type="file"
              accept="image/*,.pdf"
              style={{ display: 'none' }}
              onChange={gererScanFacture}
            />
            <button
              type="button"
              className="btn btn--secondary"
              disabled={importEnCours !== null}
              onClick={() => csvInputRef.current?.click()}
            >
              <Upload aria-hidden /> {importEnCours === 'csv' ? 'Import en cours…' : "Importer l'export CSV"}
            </button>
            <button
              type="button"
              className="btn btn--primary"
              disabled={importEnCours !== null}
              onClick={() => scanInputRef.current?.click()}
            >
              <Upload aria-hidden /> {importEnCours === 'scan' ? 'Analyse OCR…' : 'Scanner une facture'}
            </button>
          </>
        }
      />

      {feedback && (
        <Alert tone={feedback.tone} title={feedback.titre}>
          {feedback.message}
        </Alert>
      )}

      <div className="grid grid--kpi">
        <Kpi label="Facturé clients 2026 (HT)" value={formatEurRond(facture)} foot={<Source>journal VE</Source>} />
        <Kpi label="Encaissé" value={formatEurRond(encaisse)} foot={`${pctEncaisse} % du facturé · journal BQ`} />
        <Kpi label="Achats fournisseurs (HT)" value={formatEurRond(achats)} foot={<Source>journal AC</Source>} />
        <Kpi label="Reste à encaisser" value={formatEurRond(resteAEncaisser)} foot="Facturé − encaissé" />
      </div>

      <Card
        title="TVA collectée, déductible et solde"
        icon={<Percent aria-hidden />}
        action={
          <div className="row">
            <Origine api={syntheseLive} />
            <Source>GET /api/comptabilite/synthese</Source>
          </div>
        }
      >
        <div className="grid grid--3">
          <Kpi
            label="TVA collectée (ventes)"
            value={formatEur(tvaCollectee)}
            foot="Calculée sur le journal VE (taux 5,5 % / 10 % / 20 %)"
          />
          <Kpi
            label="TVA déductible (achats)"
            value={formatEur(tvaDeductible)}
            foot="Calculée sur le journal AC et les factures fournisseurs (20 %)"
          />
          <Kpi
            label={soldeTva >= 0 ? 'Solde TVA à reverser' : 'Crédit de TVA'}
            value={formatEur(Math.abs(soldeTva))}
            foot="TVA collectée − TVA déductible"
          />
        </div>
      </Card>

      <Card
        title="Flux mensuels 2026"
        icon={<BarChart3 aria-hidden />}
        action={
          <div className="row">
            <Origine api={syntheseLive} />
            <div className="tabs" role="tablist" aria-label="Affichage">
              <button
                type="button"
                role="tab"
                aria-selected={vue === 'graphique'}
                className={vue === 'graphique' ? 'tab active' : 'tab'}
                onClick={() => setVue('graphique')}
              >
                <BarChart3 aria-hidden /> Graphique
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={vue === 'tableau'}
                className={vue === 'tableau' ? 'tab active' : 'tab'}
                onClick={() => setVue('tableau')}
              >
                <Table2 aria-hidden /> Tableau
              </button>
            </div>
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
          <Source>
            {syntheseLive
              ? `${syntheseReq.data!.nb_mouvements} écritures en base`
              : 'export_compta_2026_cabinet.csv'}
          </Source>
        </div>
        {vue === 'graphique' ? (
          <GraphiqueMensuel donnees={serie} />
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
                {serie.map((m) => (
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

      {margesChantiers.length > 0 && (
        <Card
          title="Marge réelle par chantier"
          icon={<TrendingUp aria-hidden />}
          flush
          action={
            <div className="row">
              <Origine api={syntheseLive} />
              <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                CA − achats − MO réelle (55 € HT/h)
              </span>
            </div>
          }
        >
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Client / chantier</th>
                  <th className="right">CA facturé HT</th>
                  <th className="right">CA encaissé est.</th>
                  <th className="right">Coût achats</th>
                  <th className="right">Pose (réel / prévu)</th>
                  <th className="right">Coût MO réelle</th>
                  <th className="right">Marge réelle HT</th>
                  <th className="right">Taux</th>
                </tr>
              </thead>
              <tbody>
                {margesChantiers.map((m) => {
                  const tone = m.taux_marge_pct >= 30 ? 'success' : m.taux_marge_pct >= 15 ? 'warning' : 'danger'
                  return (
                    <tr key={m.client}>
                      <td><strong>{m.client}</strong></td>
                      <td className="right num">{formatEur(m.ca_facture_ht)}</td>
                      <td className="right num">{formatEur(m.ca_encaisse)}</td>
                      <td className="right num">{formatEur(m.cout_achats)}</td>
                      <td className="right num">
                        {formatNombre(m.heures_reelles)} h
                        <span className="muted"> / {formatNombre(m.heures_prevues)} h</span>
                      </td>
                      <td className="right num">{formatEur(m.cout_mo_reelle)}</td>
                      <td className="right num"><strong>{formatEur(m.marge_reelle_ht)}</strong></td>
                      <td className="right">
                        <Badge tone={tone} plain>{formatNombre(m.taux_marge_pct)} %</Badge>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card
        title="Factures fournisseurs scannées"
        icon={<ReceiptText aria-hidden />}
        flush
        action={
          <div className="row">
            <Origine api={facturesLive} />
            <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
              {facturesLive ? `${listeFactures.length} factures en base` : 'Transcrites depuis les scans'}
            </span>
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
                <th className="right" title="Plus grand écart de prix unitaire par rapport aux accords / tarifs">Écart tarif</th>
                <th>Compta</th>
              </tr>
            </thead>
            <tbody>
              {listeFactures.map((f) => (
                <tr key={`${f.numero}-${f.fournisseur}`}>
                  <td>
                    <span className="mono">{f.numero}</span>
                    <div style={{ marginTop: 4 }} title={f.scan}>
                      <Source>{f.scan.replace(/^scan_/, '').replace(/\.(jpg|jpeg|png|pdf)$/i, '')}</Source>
                    </div>
                  </td>
                  <td>
                    <strong>{f.fournisseur}</strong>
                  </td>
                  <td className="num">{f.date ? formatDate(f.date) : <span className="muted">—</span>}</td>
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
