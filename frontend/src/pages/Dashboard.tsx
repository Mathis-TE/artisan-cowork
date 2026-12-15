import { Link } from 'react-router-dom'
import { ArrowRight, BellRing, FileText, KanbanSquare, Mic, NotebookPen, Plus } from 'lucide-react'
import { Badge, Card, Kpi, Origine, PageHeader, Source, Tva } from '../components/ui'
import { api } from '../api/client'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { compta, devis as devisDemo, notes, pipeline } from '../data/mock'
import type { TauxTva } from '../data/types'
import { formatDate, formatEurRond, formatPct } from '../lib/format'
import { attestation, severite, statutDevis, statutNote } from '../lib/labels'

const nb = (s: string) => pipeline.find((p) => p.statut === s)?.nombre ?? 0
const enCours = ['brouillon', 'a_refaire', 'envoye', 'en_attente', 'relance'].reduce((t, s) => t + nb(s), 0)
const tauxSignature = (nb('signe') / (nb('signe') + nb('perdu') + nb('envoye'))) * 100
const caSigne = pipeline.find((p) => p.statut === 'signe')!.montantHt
const encaisse = compta.reduce((s, m) => s + m.encaisse, 0)
const totalDevis = pipeline.reduce((s, p) => s + p.nombre, 0)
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
          <Link to="/pre-devis" className="btn btn--primary">
            <Plus aria-hidden /> Nouvelle note de chantier
          </Link>
        }
      />

      <div className="grid grid--kpi">
        <Kpi label="Devis en cours" value={enCours} foot={`sur ${totalDevis} devis émis en 2026`} />
        <Kpi
          label="Taux de signature"
          value={Math.round(tauxSignature)}
          unit="%"
          foot="Signés / (signés + perdus + envoyés)"
        />
        <Kpi label="CA signé (HT)" value={formatEurRond(caSigne)} foot={`dont ${formatEurRond(encaisse)} encaissés`} />
        <Kpi
          label="Notes de chantier"
          value={notes.length}
          foot={`${notes.filter((n) => n.statut === 'incomplete').length} incomplètes · ${notes.filter((n) => n.statut === 'a_analyser').length} à analyser`}
        />
      </div>

      <Card title="Pipeline des devis" icon={<KanbanSquare aria-hidden />} action={<Source>SUIVI DEVIS 2026 normalisé</Source>}>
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
          action={<span className="muted" style={{ fontSize: 'var(--text-xs)' }}>{devisApi.data?.length ?? 0} en base · taux de signature {formatPct(Math.round(tauxSignature))}</span>}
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
                  <th>Attestation</th>
                  <th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {lignesDevis.slice(0, 8).map((d) => (
                  <tr key={d.numero}>
                    <td className="mono">
                      {d.numero}
                      <div style={{ marginTop: 4 }}>
                        <Origine api={d.api} />
                      </div>
                    </td>
                    <td>
                      <strong>{d.client}</strong>
                      <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>{d.ville}</div>
                    </td>
                    <td className="num">{formatDate(d.date)}</td>
                    <td className="right num">{formatEurRond(d.montantHt)}</td>
                    <td>
                      <Tva taux={d.tva} />
                    </td>
                    <td>
                      <Badge tone={attestation[d.attestation].tone} plain>
                        {attestation[d.attestation].label}
                      </Badge>
                    </td>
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
                  <Link to="/pre-devis" className="list__item">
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
                      {a.api ? ' · base de données' : ' · démo'}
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
