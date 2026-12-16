import { Link } from 'react-router-dom'
import { ArrowRight, BellRing, FileText, KanbanSquare, Mic, NotebookPen, Plus } from 'lucide-react'
import { Badge, Card, Kpi, Origine, PageHeader, Source, Tva } from '../components/ui'
import { api } from '../api/client'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { devis as devisDemo, kpi, notes, pipeline } from '../data/demo'
import type { TauxTva } from '../data/types'
import { formatDate, formatEurRond, formatPct } from '../lib/format'
import { severite, statutDevis, statutNote } from '../lib/labels'

const notesATraiter = notes.filter((n) => n.statut !== 'valide').length

/** L'API ne renvoie pas le taux d'un devis : on le déduit de TTC / HT (taux le plus proche). */
function tauxEffectif(ht: number, ttc: number): TauxTva {
  const r = ht ? (ttc / ht - 1) * 100 : 20
  return ([5.5, 10, 20] as TauxTva[]).reduce((a, b) => (Math.abs(b - r) < Math.abs(a - r) ? b : a))
}

export function Dashboard() {
  const alertesApi = useApi(chargerAlertes)
  const devisApi = useApi(api.devis)
  const alertes = alertesApi.data ?? []
  const prioritaires = alertes.filter((a) => a.severite !== 'info').slice(0, 4)

  // Devis enregistrés en base (créés depuis le pré-devis) puis historique de démo.
  const lignesDevis = [
    ...(devisApi.data ?? []).map((d) => ({
      ...d,
      montantHt: d.totalHt,
      tva: tauxEffectif(d.totalHt, d.totalTtc),
      api: true,
    })),
    ...devisDemo.map((d) => ({ ...d, api: false })),
  ]

  return (
    <>
      <PageHeader
        eyebrow="Tableau de bord"
        title="Bonjour Bruno"
        description={
          <>
            {notesATraiter} notes de chantier attendent votre regard et{' '}
            {alertesApi.data ? alertes.filter((a) => a.severite === 'critique').length : '…'} alertes sont critiques.
          </>
        }
        actions={
          <Link to="/pre-devis/note-01" className="btn btn--primary">
            <Plus aria-hidden /> Nouvelle note de chantier
          </Link>
        }
      />

      <div className="grid grid--kpi">
        <Kpi
          label="Devis en cours"
          value={kpi.enCours}
          foot={`sur ${kpi.devis} devis · ${pipeline.find((p) => p.statut === 'non_renseigne')?.nombre ?? 0} sans statut`}
        />
        <Kpi
          label="Taux de signature"
          value={Math.round(kpi.tauxSignature)}
          unit="%"
          foot="Signés / (signés + perdus + envoyés)"
        />
        <Kpi label="Montant signé" value={formatEurRond(kpi.caSigne)} foot={`Saisi au suivi · ${formatEurRond(kpi.encaisse)} encaissés en banque`} />
        <Kpi
          label="Notes de chantier"
          value={notes.length}
          foot={`${notes.filter((n) => n.statut === 'incomplete').length} incomplètes · ${notes.filter((n) => n.statut === 'a_analyser').length} à analyser`}
        />
      </div>

      <Card title="Pipeline des devis" icon={<KanbanSquare aria-hidden />} action={<div className="row"><Origine api={false} /><Source>SUIVI DEVIS 2026 · {kpi.doublonsRetires} doublons retirés</Source></div>}>
        <div className="pipeline-bar" aria-hidden>
          {pipeline.map((p) => (
            <span
              key={p.statut}
              className={`seg seg--${statutDevis[p.statut].tone}`}
              style={{ flexGrow: p.nombre }}
            />
          ))}
        </div>
        <div className="pipeline">
          {pipeline.map((p) => (
            <div key={p.statut} className="pipeline__col">
              <Badge tone={statutDevis[p.statut].tone}>{statutDevis[p.statut].label}</Badge>
              <span className="pipeline__count">{p.nombre}</span>
              <span className="pipeline__amount num">{formatEurRond(p.montantHt)}</span>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid--2-1">
        <Card
          title="Derniers devis"
          icon={<FileText aria-hidden />}
          flush
          action={<span className="muted" style={{ fontSize: 'var(--text-xs)' }}>{devisApi.data?.length ?? 0} en base · taux de signature {formatPct(Math.round(kpi.tauxSignature))}</span>}
        >
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>N°</th>
                  <th>Client</th>
                  <th>Date</th>
                  <th className="right">Montant HT</th>
                  <th>TVA</th>
                  <th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {lignesDevis.slice(0, 8).map((d) => (
                  <tr key={d.numero}>
                    <td className="mono">
                      {d.api ? <Link to={`/devis/${encodeURIComponent(d.numero)}`}>{d.numero}</Link> : d.numero}
                      {d.api && (
                        <div style={{ marginTop: 4 }}>
                          <Origine api />
                        </div>
                      )}
                    </td>
                    <td>
                      <strong>{d.client}</strong>
                      <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>{d.ville}</div>
                    </td>
                    <td className="num">{d.date ? formatDate(d.date) : <span className="muted">—</span>}</td>
                    <td className="right num">{formatEurRond(d.montantHt)}</td>
                    <td>{d.tva ? <Tva taux={d.tva} /> : <span className="muted" title="Taux illisible dans le suivi">?</span>}</td>
                    <td>
                      <Badge tone={statutDevis[d.statut].tone}>
                        {statutDevis[d.statut].label}
                        {d.statut === 'relance' && ` ${d.relances}×`}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <div className="stack">
          <Card title="Notes de chantier" icon={<NotebookPen aria-hidden />} flush>
            <ul className="list">
              {notes.map((n) => (
                <li key={n.id}>
                  <Link to="/pre-devis/note-01" className="list__item">
                    <span className="list__icon">{n.source === 'vocal' ? <Mic aria-hidden /> : <NotebookPen aria-hidden />}</span>
                    <span className="list__main">
                      <strong>{n.client}</strong>
                      <span className="mono muted">{n.fichier}</span>
                    </span>
                    <Badge tone={statutNote[n.statut].tone}>{statutNote[n.statut].label}</Badge>
                  </Link>
                </li>
              ))}
            </ul>
          </Card>

          <Card
            title="À traiter en priorité"
            icon={<BellRing aria-hidden />}
            flush
            action={
              <Link to="/alertes" className="btn btn--ghost btn--sm">
                Tout voir <ArrowRight aria-hidden />
              </Link>
            }
          >
            <ul className="list">
              {prioritaires.map((a) => (
                <li key={a.id} className="list__item">
                  <span className={`dot dot--${severite[a.severite].tone}`} aria-label={severite[a.severite].label} />
                  <span className="list__main">
                    <strong>{a.titre}</strong>
                    <span className="muted">
                      {a.module}
                      {a.api ? ' · base de données' : ' · fichiers sources'}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </>
  )
}
