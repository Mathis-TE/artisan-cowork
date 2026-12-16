import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { FilePlus2, KanbanSquare, NotebookPen } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader, Source } from '../components/ui'
import { affaires as api, PHASES, type Affaire, type Phase, type TypeClient } from '../api/affaires'
import { useApi } from '../api/useApi'
import { formatEurRond } from '../lib/format'
import { statutDevis } from '../lib/labels'

export function Affaires() {
  const liste = useApi(api.lister)
  const [erreur, setErreur] = useState<string | null>(null)
  const [creation, setCreation] = useState(false)

  async function deplacer(a: Affaire, phase: Phase) {
    setErreur(null)
    try {
      await api.changerPhase(a.id, phase)
      liste.recharger()
    } catch (e) {
      setErreur(`${a.client_nom} : ${(e as Error).message}`)
    }
  }

  const toutes = liste.data ?? []

  return (
    <>
      <PageHeader
        eyebrow="Suivi commercial"
        title="Pipeline des affaires"
        description="Chaque affaire avance de la première prise de contact à la signature. Ouvrez une fiche client pour ajouter des notes et générer le devis."
        actions={
          <button className="btn btn--primary" onClick={() => setCreation((c) => !c)}>
            <FilePlus2 aria-hidden /> Nouvelle affaire
          </button>
        }
      />
      {erreur && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="danger" title="Action refusée">{erreur}</Alert>
        </div>
      )}
      {creation && (
        <NouvelleAffaire
          onCree={() => {
            setCreation(false)
            liste.recharger()
          }}
        />
      )}
      <Card title="Affaires en cours" icon={<KanbanSquare aria-hidden />} action={<Source>GET /api/affaires</Source>}>
        <EtatChargement chargement={liste.chargement && !liste.data} erreur={liste.erreur} recharger={liste.recharger} />
        {liste.data && (
          <div className="kanban">
            {PHASES.map((p) => {
              const ici = toutes.filter((a) => a.phase === p.code)
              return (
                <section key={p.code} className="kanban__col" aria-label={p.label}>
                  <header className="kanban__head">
                    <span>{p.label}</span>
                    <span className="kanban__count">{ici.length}</span>
                  </header>
                  {ici.map((a) => (
                    <CarteAffaire key={a.id} affaire={a} onPhase={(ph) => deplacer(a, ph)} />
                  ))}
                  {ici.length === 0 && <p className="kanban__vide">Aucune affaire</p>}
                </section>
              )
            })}
          </div>
        )}
      </Card>
    </>
  )
}

function CarteAffaire({ affaire: a, onPhase }: { affaire: Affaire; onPhase: (p: Phase) => void }) {
  return (
    <article className="deal" aria-label={`${a.client_nom} — ${a.titre}`}>
      <Link to={`/clients/${a.client_id}`} className="deal__client">
        {a.client_nom}
      </Link>
      <span className="deal__titre">{a.titre}</span>
      <div className="deal__meta">
        {a.ville && <span>{a.ville}</span>}
        {a.budget_ht !== null && <span>Budget {formatEurRond(a.budget_ht)}</span>}
        <span>
          <NotebookPen aria-hidden /> {a.nb_notes} note{a.nb_notes > 1 ? 's' : ''}
        </span>
      </div>
      {a.devis_numero && a.devis_statut && (
        <Link to={`/devis/${a.devis_numero}`}>
          <Badge tone={statutDevis[a.devis_statut].tone}>
            {a.devis_numero} · {statutDevis[a.devis_statut].label}
          </Badge>
        </Link>
      )}
      <select
        className="input input--sm"
        aria-label="Phase"
        value={a.phase}
        onChange={(e) => onPhase(e.target.value as Phase)}
      >
        {PHASES.map((p) => (
          <option key={p.code} value={p.code}>
            {p.label}
          </option>
        ))}
      </select>
    </article>
  )
}

function NouvelleAffaire({ onCree }: { onCree: () => void }) {
  const [client, setClient] = useState('')
  const [type, setType] = useState<TypeClient>('particulier')
  const [titre, setTitre] = useState('')
  const [ville, setVille] = useState('')
  const [erreur, setErreur] = useState<string | null>(null)

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    try {
      await api.creer({ client_nom: client.trim(), type_client: type, titre: titre.trim(), ville: ville.trim() })
      onCree()
    } catch (err) {
      setErreur((err as Error).message)
    }
  }

  return (
    <div style={{ marginBottom: 'var(--space-4)' }}>
      <Card title="Nouvelle affaire">
        <form className="form-ligne" onSubmit={envoyer}>
          <div className="field">
            <label htmlFor="na-client">Client</label>
            <input id="na-client" className="input" required value={client} onChange={(e) => setClient(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="na-type">Type</label>
            <select id="na-type" className="input" value={type} onChange={(e) => setType(e.target.value as TypeClient)}>
              <option value="particulier">Particulier</option>
              <option value="sci">SCI</option>
              <option value="collectivite">Collectivité</option>
              <option value="pro">Professionnel</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="na-titre">Objet</label>
            <input id="na-titre" className="input" required value={titre} onChange={(e) => setTitre(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="na-ville">Ville</label>
            <input id="na-ville" className="input" value={ville} onChange={(e) => setVille(e.target.value)} />
          </div>
          <button className="btn btn--primary" type="submit">
            Créer
          </button>
        </form>
        {erreur && <Alert tone="danger" title="Création refusée">{erreur}</Alert>}
      </Card>
    </div>
  )
}
