import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, FileSignature, Wand2 } from 'lucide-react'
import { Badge, Card, EtatChargement, PageHeader, Source } from '../components/ui'
import { NotesAffaire } from '../components/NotesAffaire'
import { NoteMedia } from '../components/NoteMedia'
import { affaires as api, CHAMPS_CONTEXTE, libelleContexte, PHASES, type Affaire } from '../api/affaires'
import { useApi } from '../api/useApi'
import { formatDate, formatEur, formatEurRond } from '../lib/format'
import { statutDevis } from '../lib/labels'

const TYPES = { particulier: 'Particulier', sci: 'SCI', collectivite: 'Collectivité', pro: 'Professionnel' }

export function ClientFiche() {
  const id = Number(useParams().id)
  const client = useApi(() => api.client(id), [id])
  const c = client.data

  return (
    <>
      <div>
        <Link to="/affaires" className="btn btn--ghost btn--sm">
          <ArrowLeft aria-hidden /> Pipeline
        </Link>
      </div>
      <EtatChargement chargement={client.chargement && !c} erreur={client.erreur} recharger={client.recharger} />
      {c && (
        <>
          <PageHeader
            eyebrow={`Fiche client · ${TYPES[c.type_client] ?? c.type_client}`}
            title={c.nom}
            description={[c.telephone, c.email].filter(Boolean).join(' · ') || undefined}
          />
          <div className="stack">
            {c.affaires.map((a) => (
              <AffaireBloc key={a.id} affaire={a} />
            ))}
          </div>
        </>
      )}
    </>
  )
}

function AffaireBloc({ affaire }: { affaire: Affaire }) {
  const detail = useApi(() => api.detail(affaire.id), [affaire.id])
  const a = detail.data
  const phase = PHASES.find((p) => p.code === affaire.phase)?.label

  return (
    <Card
      title={
        <>
          {affaire.titre} <Badge plain>{phase}</Badge>
        </>
      }
      action={
        <Link to={`/affaires/${affaire.id}/devis`} className="btn btn--primary btn--sm">
          <Wand2 aria-hidden /> Générer un devis
        </Link>
      }
    >
      <EtatChargement chargement={detail.chargement && !a} erreur={detail.erreur} recharger={detail.recharger} />
      {a && (
        <div className="grid grid--2-1">
          <div>
            <h4 className="sous-titre">Notes</h4>
            <NotesAffaire
              affaireId={a.id}
              notes={a.notes}
              onChange={detail.recharger}
              ajoutMedia={(type, proposer) => <NoteMedia key={type} affaireId={a.id} type={type} proposer={proposer} />}
            />
          </div>
          <div className="stack">
            <div>
              <h4 className="sous-titre">Chantier</h4>
              <dl className="facts">
                {a.ville && (
                  <>
                    <dt>Ville</dt>
                    <dd>{a.ville}</dd>
                  </>
                )}
                {a.budget_ht !== null && (
                  <>
                    <dt>Budget annoncé</dt>
                    <dd>{formatEurRond(a.budget_ht)}</dd>
                  </>
                )}
                {CHAMPS_CONTEXTE.map(({ champ, label }) => (
                  <div key={champ} style={{ display: 'contents' }}>
                    <dt>{label}</dt>
                    <dd className={a[champ] === null ? 'muted' : undefined}>{libelleContexte(a[champ])}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <div>
              <h4 className="sous-titre">
                <FileSignature aria-hidden /> Devis
              </h4>
              {a.devis.length === 0 && <p className="muted">Pas encore de devis.</p>}
              <ul className="list">
                {a.devis.map((d) => (
                  <li key={d.numero} className="list__item">
                    <Link to={`/devis/${d.numero}`}>{d.numero}</Link>
                    <span className="muted">{formatDate(d.date_emission)}</span>
                    <span className="num">{formatEur(Number(d.total_ttc))} TTC</span>
                    <Badge tone={statutDevis[d.statut].tone}>{statutDevis[d.statut].label}</Badge>
                  </li>
                ))}
              </ul>
            </div>
            <Source>GET /api/affaires/{a.id}</Source>
          </div>
        </div>
      )}
    </Card>
  )
}
