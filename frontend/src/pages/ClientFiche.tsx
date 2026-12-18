/** Fiche client (route /clients/:id) : ses affaires, leurs notes et l'accès au devis assisté. */
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, FileSignature, Trash2, Wand2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader } from '../components/ui'
import { NotesAffaire } from '../components/NotesAffaire'
import { NoteMedia } from '../components/NoteMedia'
import { affaires as api, CHAMPS_CONTEXTE, libelleContexte, PHASES, type Affaire } from '../api/affaires'
import { useApi } from '../api/useApi'
import { formatDate, formatEur, formatEurRond } from '../lib/format'
import { statutDevis } from '../lib/labels'

const TYPES = { particulier: 'Particulier', sci: 'SCI', collectivite: 'Collectivité', pro: 'Professionnel' }

/** Fiche d'un client et de ses affaires. */
export function ClientFiche() {
  const id = Number(useParams().id)
  const client = useApi(() => api.client(id), [id])
  const c = client.data
  const naviguer = useNavigate()

  // Sans affaire restante, la fiche serait vide : on revient au pipeline.
  async function apresSuppression() {
    const reste = await api.client(id).catch(() => null)
    if (!reste || reste.affaires.length === 0) naviguer('/affaires')
    else client.recharger()
  }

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
              <AffaireBloc key={a.id} affaire={a} onSupprimee={apresSuppression} />
            ))}
          </div>
        </>
      )}
    </>
  )
}

function AffaireBloc({ affaire, onSupprimee }: { affaire: Affaire; onSupprimee: () => void }) {
  const detail = useApi(() => api.detail(affaire.id), [affaire.id])
  const a = detail.data
  const phase = PHASES.find((p) => p.code === affaire.phase)?.label
  const [confirmation, setConfirmation] = useState(false)
  const [refus, setRefus] = useState<string | null>(null)
  const [enCours, setEnCours] = useState(false)

  async function supprimer() {
    setRefus(null)
    setEnCours(true)
    try {
      await api.supprimer(affaire.id)
      onSupprimee()
    } catch (e) {
      setRefus((e as Error).message)
      setConfirmation(false)
      setEnCours(false)
    }
  }

  function demander(oui: boolean) {
    setRefus(null)
    setConfirmation(oui)
  }

  return (
    <Card
      title={
        <>
          {affaire.titre} <Badge plain>{phase}</Badge>
        </>
      }
      action={
        confirmation ? (
          <div className="row">
            <button className="btn btn--danger btn--sm" onClick={supprimer} disabled={enCours}>
              <Trash2 aria-hidden /> Confirmer la suppression
            </button>
            <button className="btn btn--ghost btn--sm" onClick={() => demander(false)} disabled={enCours}>
              Annuler
            </button>
          </div>
        ) : (
          <div className="row">
            <button className="btn btn--ghost btn--sm" onClick={() => demander(true)}>
              <Trash2 aria-hidden /> Supprimer l’affaire
            </button>
            <Link to={`/affaires/${affaire.id}/devis`} className="btn btn--primary btn--sm">
              <Wand2 aria-hidden /> Générer un devis
            </Link>
          </div>
        )
      }
    >
      {(confirmation || refus) && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          {confirmation ? (
            <Alert tone="warning" title="Supprimer cette affaire ?">
              Ses notes, ses devis en brouillon ou refusés et ses poses seront supprimés. Le client est conservé.
            </Alert>
          ) : (
            <Alert tone="danger" title="Suppression impossible">{refus}</Alert>
          )}
        </div>
      )}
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
          </div>
        </div>
      )}
    </Card>
  )
}
