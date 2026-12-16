import { Link } from 'react-router-dom'
import { ArrowRight, BellRing, FileText, KanbanSquare, Mic, NotebookPen, Plus } from 'lucide-react'
import { Badge, Card, Kpi, Origine, PageHeader, Source, Tva } from '../components/ui'
import { api } from '../api/client'
import { chargerAlertes } from '../api/alertes'
import { useApi } from '../api/useApi'
import { devis as devisDemo, kpi as kpiDemo, notes as notesDemo, pipeline as pipelineDemo } from '../data/demo'
import type { StatutDevis, StatutNote, TauxTva } from '../data/types'
import { formatDate, formatEurRond, formatPct } from '../lib/format'
import { severite, statutDevis, statutNote } from '../lib/labels'

/** Déduit le taux de TVA le plus proche de TTC / HT si non fourni explicitement. */
function tauxEffectif(ht: number, ttc: number, resume: number | null): TauxTva | null {
  if (resume === 5.5 || resume === 10 || resume === 20) return resume
  if (!ht) return null
  const r = (ttc / ht - 1) * 100
  return ([5.5, 10, 20] as TauxTva[]).reduce((a, b) => (Math.abs(b - r) < Math.abs(a - r) ? b : a))
}

interface PipelineAffiche {
  statut: StatutDevis
  nombre: number
  montantHt: number
}

interface DevisLigneAffiche {
  numero: string
  client: string
  ville: string
  date: string | null
  montantHt: number
  tva: TauxTva | null
  statut: StatutDevis
  relances: number
  api: boolean
  peutOuvrirDocument: boolean
}

interface NoteAffichee {
  id: string
  cible: string
  client: string
  fichier: string
  source: 'texte' | 'vocal'
  statut: StatutNote
}

export function Dashboard() {
  const alertesApi = useApi(chargerAlertes)
  const crmReq = useApi(api.crmDashboard)
  const notesReq = useApi(api.notesChantier)

  const crmLive = crmReq.data !== null
  const notesLive = notesReq.data !== null && notesReq.data.notes.length > 0

  const alertes = alertesApi.data ?? []
  const prioritaires = alertes.filter((a) => a.severite !== 'info').slice(0, 4)

  const enCours = crmLive ? crmReq.data!.en_cours : kpiDemo.enCours
  const devisTotal = crmLive ? crmReq.data!.devis_total : kpiDemo.devis
  const tauxSignature = crmLive ? crmReq.data!.taux_signature : kpiDemo.tauxSignature
  const caSigne = crmLive ? crmReq.data!.ca_signe_ht : kpiDemo.caSigne
  const caEncaisse = crmLive ? crmReq.data!.ca_encaisse_ht : kpiDemo.encaisse
  const doublonsRetires = crmLive ? crmReq.data!.doublons_detectes : kpiDemo.doublonsRetires

  const pipelineBrut: PipelineAffiche[] = crmLive
    ? crmReq.data!.pipeline.map((p) => ({
        statut: p.statut,
        nombre: p.nombre,
        montantHt: p.montant_ht,
      }))
    : pipelineDemo

  const pipelineAffiche = pipelineBrut.filter((p) => p.nombre > 0 || p.statut !== 'non_renseigne')
  const sansStatut = pipelineBrut.find((p) => p.statut === 'non_renseigne')?.nombre ?? 0

  const lignesDevis: DevisLigneAffiche[] = crmLive
    ? crmReq.data!.devis_recents.slice(0, 8).map((d) => ({
        numero: d.numero,
        client: d.client,
        ville: d.ville,
        date: d.date_emission,
        montantHt: d.total_ht,
        tva: tauxEffectif(d.total_ht, d.total_ttc, d.taux_tva_resume),
        statut: d.statut,
        relances: d.nb_relances,
        api: true,
        peutOuvrirDocument: d.source_import === 'application',
      }))
    : devisDemo.slice(0, 8).map((d) => ({
        numero: d.numero,
        client: d.client,
        ville: d.ville,
        date: d.date,
        montantHt: d.montantHt,
        tva: d.tva,
        statut: d.statut,
        relances: d.relances,
        api: false,
        peutOuvrirDocument: false,
      }))

  const listeNotes: NoteAffichee[] = notesLive
    ? [...notesReq.data!.notes]
        .sort((a, b) => a.id - b.id)
        .map((n) => ({
          id: String(n.id),
          cible: `/pre-devis/note-01?note=${n.id}`,
          client: n.fichier === 'note_01.txt' && n.client_nom.trim().toLowerCase() === 'gaudin'
            ? 'M. et Mme Gaudin'
            : n.client_nom,
          fichier: n.fichier || `note_${n.id}.txt`,
          source: n.source_type === 'vocal' ? 'vocal' : 'texte',
          statut: n.statut_note,
        }))
    : notesDemo.map((n) => ({
        id: n.id,
        cible: '/pre-devis/note-01',
        client: n.client,
        fichier: n.fichier,
        source: n.source,
        statut: n.statut,
      }))

  const notesCompteurs = notesLive
    ? notesReq.data!.compteurs
    : crmLive
      ? crmReq.data!.notes_compteurs
      : {
          total: notesDemo.length,
          incomplete: notesDemo.filter((n) => n.statut === 'incomplete').length,
          a_analyser: notesDemo.filter((n) => n.statut === 'a_analyser').length,
          pre_devis: notesDemo.filter((n) => n.statut === 'pre_devis').length,
          valide: notesDemo.filter((n) => n.statut === 'valide').length,
        }
  const notesATraiter = notesCompteurs.total - notesCompteurs.valide

  return (
    <>
      <PageHeader
        eyebrow="Tableau de bord"
        title="Bonjour Bruno"
        description={
          <>
            {notesATraiter} note{notesATraiter > 1 ? 's' : ''} de chantier attendent votre regard et{' '}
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
          value={enCours}
          foot={`sur ${devisTotal} devis · ${pipelineBrut.find((p) => p.statut === 'en_attente')?.nombre ?? 0} en attente`}
        />
        <Kpi
          label="Taux de signature"
          value={Math.round(tauxSignature)}
          unit="%"
          foot="Signés / (signés + refusés + envoyés)"
        />
        <Kpi
          label="Montant signé"
          value={formatEurRond(caSigne)}
          foot={`Saisi au suivi · ${formatEurRond(caEncaisse)} encaissés en banque`}
        />
        <Kpi
          label="Notes de chantier"
          value={notesCompteurs.total}
          foot={`${notesCompteurs.incomplete} incomplètes · ${notesCompteurs.a_analyser} à analyser`}
        />
      </div>

      <Card
        title="Pipeline des devis"
        icon={<KanbanSquare aria-hidden />}
        action={
          <div className="row">
            <Origine api={crmLive} />
            <Source>
              {crmLive ? `GET /api/crm/dashboard · ${doublonsRetires} doublons retirés` : `SUIVI DEVIS 2026 · ${doublonsRetires} doublons retirés`}
            </Source>
          </div>
        }
      >
        <div className="pipeline-bar" aria-hidden>
          {pipelineAffiche.map((p) => (
            <span
              key={p.statut}
              className={`seg seg--${statutDevis[p.statut].tone}`}
              style={{ flexGrow: p.nombre }}
            />
          ))}
        </div>
        <div className="pipeline">
          {pipelineAffiche.map((p) => (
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
          action={
            <div className="row">
              <Origine api={crmLive} />
              <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                {devisTotal} en base · taux de signature {formatPct(Math.round(tauxSignature))}
              </span>
            </div>
          }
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
                {lignesDevis.map((d) => (
                  <tr key={d.numero}>
                    <td className="mono">
                      {d.peutOuvrirDocument ? <Link to={`/devis/${encodeURIComponent(d.numero)}`}>{d.numero}</Link> : d.numero}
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
          <Card
            title="Notes de chantier"
            icon={<NotebookPen aria-hidden />}
            flush
            action={<Origine api={notesLive} />}
          >
            <ul className="list">
              {listeNotes.map((n) => (
                <li key={n.id}>
                  <Link to={n.cible} className="list__item">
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
