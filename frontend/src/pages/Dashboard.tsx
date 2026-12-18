/** Tableau de bord (route /) : chiffres clés, alertes du jour, affaires et derniers devis. */
import { Link } from 'react-router-dom'
import { ArrowRight, BellRing, FileText, KanbanSquare, NotebookPen, Plus } from 'lucide-react'
import { Badge, Card, EtatChargement, Kpi, PageHeader, Tva } from '../components/ui'
import { api } from '../api/client'
import { affaires as apiAffaires, PHASES } from '../api/affaires'
import { chargerAlertes } from '../api/alertes'
import { metier } from '../api/metier'
import { useApi } from '../api/useApi'
import type { TauxTva } from '../data/types'
import { formatDate, formatEurRond } from '../lib/format'
import { severite, statutDevis } from '../lib/labels'

const TONS = { contact: 'neutral', visite: 'info', devis_a_faire: 'warning', devis_envoye: 'brand', signe: 'success', perdu: 'danger' } as const

/** L'API ne renvoie pas le taux d'un devis : on le déduit de TTC / HT (taux le plus proche). */
function tauxEffectif(ht: number, ttc: number): TauxTva {
  const r = ht ? (ttc / ht - 1) * 100 : 20
  return ([5.5, 10, 20] as TauxTva[]).reduce((a, b) => (Math.abs(b - r) < Math.abs(a - r) ? b : a))
}

/** Vue d'ensemble du matin pour Bruno, assemblée à partir de quatre appels à l'API. */
export function Dashboard() {
  const alertesApi = useApi(chargerAlertes)
  const devisApi = useApi(api.devis)
  const affairesApi = useApi(apiAffaires.lister)
  const compta = useApi(metier.synthese)

  const affaires = affairesApi.data ?? []
  const devis = devisApi.data ?? []
  const alertes = alertesApi.data ?? []
  const prioritaires = alertes.filter((a) => a.severite !== 'info').slice(0, 4)
  const enCours = affaires.filter((a) => a.phase !== 'signe' && a.phase !== 'perdu')
  const aChiffrer = affaires.filter((a) => a.phase === 'visite' || a.phase === 'devis_a_faire')
  const signes = devis.filter((d) => d.statut === 'signe')
  const decides = devis.filter((d) => ['signe', 'refuse', 'envoye', 'en_attente', 'relance'].includes(d.statut))

  return (
    <>
      <PageHeader
        eyebrow="Tableau de bord"
        title="Bonjour Bruno"
        description={
          <>
            {aChiffrer.length} affaire{aChiffrer.length > 1 ? 's' : ''} à chiffrer et{' '}
            {alertesApi.data ? alertes.filter((a) => a.severite === 'critique').length : '…'} alertes critiques.
          </>
        }
        actions={
          <Link to="/affaires" className="btn btn--primary">
            <Plus aria-hidden /> Nouvelle affaire
          </Link>
        }
      />

      <div className="grid grid--kpi">
        <Kpi label="Affaires en cours" value={enCours.length} foot={`${aChiffrer.length} à chiffrer`} />
        <Kpi label="Devis enregistrés" value={devis.length} foot={`${signes.length} signés`} />
        <Kpi
          label="Taux de signature"
          value={decides.length ? Math.round((signes.length / decides.length) * 100) : 0}
          unit="%"
          foot="Signés / devis envoyés"
        />
        <Kpi
          label="Facturé 2026 (HT)"
          value={compta.data ? formatEurRond(compta.data.totaux.facture_ht) : '…'}
          foot={compta.data ? `${formatEurRond(compta.data.totaux.reste_a_encaisser)} restent à encaisser` : undefined}
        />
      </div>

      <Card
        title="Pipeline des affaires"
        icon={<KanbanSquare aria-hidden />}
        action={
          <Link to="/affaires" className="btn btn--ghost btn--sm">
            Ouvrir <ArrowRight aria-hidden />
          </Link>
        }
      >
        <EtatChargement chargement={affairesApi.chargement && !affairesApi.data} erreur={affairesApi.erreur} recharger={affairesApi.recharger} />
        <div className="pipeline-bar" aria-hidden>
          {PHASES.map((p) => (
            <span key={p.code} className={`seg seg--${TONS[p.code]}`} style={{ flexGrow: affaires.filter((a) => a.phase === p.code).length }} />
          ))}
        </div>
        <div className="pipeline pipeline--6">
          {PHASES.map((p) => {
            const ici = affaires.filter((a) => a.phase === p.code)
            return (
              <div key={p.code} className="pipeline__col">
                <Badge tone={TONS[p.code]}>{p.label}</Badge>
                <span className="pipeline__count">{ici.length}</span>
                <span className="pipeline__amount num">{formatEurRond(ici.reduce((s, a) => s + (a.budget_ht ?? 0), 0))}</span>
              </div>
            )
          })}
        </div>
      </Card>

      <div className="grid grid--2-1">
        <Card title="Derniers devis" icon={<FileText aria-hidden />} flush>
          <EtatChargement chargement={devisApi.chargement && !devisApi.data} erreur={devisApi.erreur} recharger={devisApi.recharger} />
          {devisApi.data && devis.length === 0 && <div className="empty">Aucun devis : générez-en un depuis une affaire.</div>}
          {devis.length > 0 && (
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
                  {devis.slice(0, 8).map((d) => (
                    <tr key={d.numero}>
                      <td className="mono">
                        <Link to={`/devis/${encodeURIComponent(d.numero)}`}>{d.numero}</Link>
                      </td>
                      <td>
                        <strong>{d.client}</strong>
                        <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>{d.ville}</div>
                      </td>
                      <td className="num">{formatDate(d.date)}</td>
                      <td className="right num">{formatEurRond(d.totalHt)}</td>
                      <td>
                        <Tva taux={tauxEffectif(d.totalHt, d.totalTtc)} />
                      </td>
                      <td>
                        <Badge tone={statutDevis[d.statut].tone}>{statutDevis[d.statut].label}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <div className="stack">
          <Card title="À chiffrer" icon={<NotebookPen aria-hidden />} flush>
            {aChiffrer.length === 0 && <div className="empty">Rien à chiffrer.</div>}
            <ul className="list">
              {aChiffrer.map((a) => (
                <li key={a.id}>
                  <Link to={`/affaires/${a.id}/devis`} className="list__item">
                    <span className="list__icon">
                      <NotebookPen aria-hidden />
                    </span>
                    <span className="list__main">
                      <strong>{a.client_nom}</strong>
                      <span className="muted">
                        {a.titre} · {a.nb_notes} note{a.nb_notes > 1 ? 's' : ''}
                      </span>
                    </span>
                    <Badge tone={TONS[a.phase]}>{PHASES.find((p) => p.code === a.phase)?.label}</Badge>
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
                    <span className="muted">{a.module}</span>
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
