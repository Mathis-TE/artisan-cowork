import { CalendarDays, Gauge } from 'lucide-react'
import { Badge, Card, EtatChargement, Kpi, PageHeader, Source } from '../components/ui'
import { metier, type Pose } from '../api/metier'
import { useApi } from '../api/useApi'
import { formatNombre } from '../lib/format'

const ecartTexte = (e: number | null) => (e === null ? '—' : `${e > 0 ? '+' : ''}${formatNombre(e)} h`)

export function Planning() {
  const planning = useApi(metier.planning)
  const p = planning.data
  const semaines = new Map<string, Pose[]>()
  for (const pose of p?.poses ?? []) semaines.set(pose.semaine, [...(semaines.get(pose.semaine) ?? []), pose])

  return (
    <>
      <PageHeader
        eyebrow="Atelier"
        title="Planning des poses"
        description="Heures prévues au devis contre heures réellement passées sur le chantier : de quoi ajuster les temps de pose."
      />
      <EtatChargement chargement={planning.chargement && !p} erreur={planning.erreur} recharger={planning.recharger} />
      {p && (
        <>
          <div className="grid grid--kpi">
            <Kpi label="Poses" value={p.resume.total_poses} foot={`${p.resume.poses_terminees} terminées`} />
            <Kpi label="Heures prévues" value={formatNombre(p.resume.heures_prevues_totales)} unit="h" foot="Poses terminées" />
            <Kpi label="Écart réel" value={ecartTexte(p.resume.ecart_total_heures)} foot={`${formatNombre(p.resume.heures_reelles_totales)} h réelles`} />
            <Kpi label="Retours SAV" value={p.resume.nb_incidents_sav} foot="Notes d'incident « SAV »" />
          </div>
          <Card title="Écart par ouvrage" icon={<Gauge aria-hidden />} flush action={<Source>GET /api/crm/planning</Source>}>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Ouvrage</th>
                    <th className="right">Poses</th>
                    <th className="right">Prévu</th>
                    <th className="right">Réel</th>
                    <th className="right">Écart</th>
                    <th className="right">SAV</th>
                  </tr>
                </thead>
                <tbody>
                  {p.par_ouvrage.map((o) => (
                    <tr key={o.ouvrage}>
                      <td>{o.ouvrage}</td>
                      <td className="right num">{o.poses}</td>
                      <td className="right num">{formatNombre(o.prevues)} h</td>
                      <td className="right num">{formatNombre(o.reelles)} h</td>
                      <td className="right num">
                        <Badge tone={o.ecart_pct > 15 ? 'danger' : o.ecart_pct > 5 ? 'warning' : 'success'} plain>
                          {o.ecart_pct > 0 ? '+' : ''}
                          {formatNombre(o.ecart_pct)} %
                        </Badge>
                      </td>
                      <td className="right num">{o.sav || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          {[...semaines].map(([semaine, poses]) => (
            <Card key={semaine} title={`Semaine ${semaine}`} icon={<CalendarDays aria-hidden />} flush>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Jour</th>
                      <th>Équipe</th>
                      <th>Client</th>
                      <th>Ouvrage</th>
                      <th className="right">Prévu</th>
                      <th className="right">Réel</th>
                      <th className="right">Écart</th>
                      <th>Incident</th>
                    </tr>
                  </thead>
                  <tbody>
                    {poses.map((x) => (
                      <tr key={x.id}>
                        <td>{x.jour}</td>
                        <td>{x.equipe}</td>
                        <td>
                          <strong>{x.client_nom}</strong>
                          <div className="muted">{x.adresse}</div>
                        </td>
                        <td>{x.ouvrage}</td>
                        <td className="right num">{formatNombre(x.heures_prevues)} h</td>
                        <td className="right num">{x.heures_reelles === null ? '—' : `${formatNombre(x.heures_reelles)} h`}</td>
                        <td className="right num">{ecartTexte(x.ecart_heures)}</td>
                        <td>{x.note_incident || <span className="muted">—</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ))}
        </>
      )}
    </>
  )
}
