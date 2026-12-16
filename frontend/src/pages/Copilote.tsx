import { Fragment, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { MessageSquare, RotateCcw, Send, Waypoints } from 'lucide-react'
import { Alert, Badge, Card, PageHeader, Source } from '../components/ui'
import { api, type MessageCopilote, type ReponseCopilote } from '../api/client'

const SUGGESTIONS = [
  'Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? Maison de 1978.',
  'Le volet roulant solaire Bubendorff peut-il passer à 5,5 % ?',
  "Quels fournisseurs ont un accord en vigueur aujourd'hui ?",
  'Chantier au 3e étage sans ascenseur : quelle majoration de pose ?',
]

const NOMS_OUTILS: Record<string, string> = {
  catalogue: 'Catalogue',
  fiche_produit: 'Fiche produit',
  regle_tva: 'Règle de TVA',
  majorations: 'Majorations',
  accords_fournisseurs: 'Accords fournisseurs',
  detail_regle: 'Détail de règle',
  requete_cypher: 'Requête Cypher (lecture seule)',
}

interface Echange {
  question: string
  reponse?: ReponseCopilote
  erreur?: string
}

/** Rendu sobre du texte du LLM : paragraphes, puces et **gras**, sans HTML injecté. */
export function TexteReponse({ texte }: { texte: string }) {
  const enLigne = (ligne: string): ReactNode[] =>
    ligne.split(/(\*\*[^*]+\*\*)/g).map((m, i) =>
      m.startsWith('**') && m.endsWith('**') ? <strong key={i}>{m.slice(2, -2)}</strong> : <Fragment key={i}>{m}</Fragment>,
    )
  const blocs: ReactNode[] = []
  let puces: string[] = []
  const viderPuces = () => {
    if (puces.length) blocs.push(<ul key={blocs.length}>{puces.map((p, i) => <li key={i}>{enLigne(p)}</li>)}</ul>)
    puces = []
  }
  for (const brute of texte.split('\n')) {
    const ligne = brute.trim()
    const puce = ligne.match(/^([-*•]|\d+\.)\s+(.*)$/)
    if (puce) puces.push(puce[2])
    else {
      viderPuces()
      if (ligne) blocs.push(<p key={blocs.length}>{enLigne(ligne.replace(/^#+\s*/, ''))}</p>)
    }
  }
  viderPuces()
  return <div className="copilote__texte">{blocs}</div>
}

export function CheminGraphe({ reponse }: { reponse: ReponseCopilote }) {
  if (!reponse.outils.length) return <p className="copilote__meta">Aucun appel au graphe pour cette réponse.</p>
  return (
    <details className="copilote__chemin">
      <summary>
        <Waypoints aria-hidden />
        Chemin dans le graphe · {reponse.outils.length} appel{reponse.outils.length > 1 ? 's' : ''}
      </summary>
      <ol>
        {reponse.outils.map((o, i) => (
          <li key={i}>
            <strong>{NOMS_OUTILS[o.nom] ?? o.nom}</strong>{' '}
            <code>{JSON.stringify(o.arguments)}</code>
            {o.erreur && <Badge tone="danger">{o.erreur}</Badge>}
          </li>
        ))}
      </ol>
      <p className="copilote__meta">
        Modèle : {reponse.modele} · {reponse.jetons} jetons
      </p>
    </details>
  )
}

export function Copilote() {
  const [echanges, setEchanges] = useState<Echange[]>([])
  const [question, setQuestion] = useState('')
  const [enCours, setEnCours] = useState(false)
  const champ = useRef<HTMLTextAreaElement>(null)

  const historique = (): MessageCopilote[] =>
    echanges.flatMap((e) =>
      e.reponse
        ? [
            { role: 'user' as const, content: e.question },
            { role: 'assistant' as const, content: e.reponse.reponse },
          ]
        : [],
    )

  const poser = async (texte: string) => {
    const q = texte.trim()
    if (!q || enCours) return
    setQuestion('')
    setEnCours(true)
    const passe = historique()
    setEchanges((l) => [...l, { question: q }])
    try {
      const reponse = await api.questionCopilote(q, passe)
      setEchanges((l) => l.map((e, i) => (i === l.length - 1 ? { ...e, reponse } : e)))
    } catch (err) {
      setEchanges((l) => l.map((e, i) => (i === l.length - 1 ? { ...e, erreur: (err as Error).message } : e)))
    } finally {
      setEnCours(false)
      champ.current?.focus()
    }
  }

  const envoyer = (ev: FormEvent) => {
    ev.preventDefault()
    void poser(question)
  }

  const raccourci = (ev: KeyboardEvent<HTMLTextAreaElement>) => {
    if (ev.key === 'Enter' && !ev.shiftKey) {
      ev.preventDefault()
      void poser(question)
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Question au référentiel"
        title="Demandez au copilote"
        description="Les réponses viennent du graphe de connaissances : produits, règles RGE et TVA, accords. Chacune cite ses sources."
        actions={
          echanges.length > 0 && (
            <button className="btn btn--secondary" onClick={() => setEchanges([])} disabled={enCours}>
              <RotateCcw aria-hidden />
              Nouvelle conversation
            </button>
          )
        }
      />

      <Card title="Conversation" icon={<MessageSquare aria-hidden />}>
        <div className="copilote" aria-live="polite">
          {echanges.length === 0 && (
            <div className="copilote__vide">
              <p>Quelques questions pour commencer :</p>
              <div className="copilote__suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="btn btn--secondary btn--sm" onClick={() => void poser(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {echanges.map((e, i) => (
            <div key={i} className="copilote__echange">
              <div className="copilote__question">{e.question}</div>
              {!e.reponse && !e.erreur && <div className="copilote__attente">Le copilote interroge le graphe…</div>}
              {e.erreur && (
                <Alert tone="danger" title="Le copilote n'a pas pu répondre">
                  {e.erreur}
                </Alert>
              )}
              {e.reponse && (
                <div className="copilote__reponse">
                  <TexteReponse texte={e.reponse.reponse} />
                  {e.reponse.alertes.map((a) => (
                    <Alert key={a} tone="warning" title="Garde-fou">
                      {a}
                    </Alert>
                  ))}
                  {e.reponse.sources.length > 0 && (
                    <div className="copilote__sources">
                      {e.reponse.sources.map((s) => (
                        <Source key={s} rule={/^[A-Z]{3}-/.test(s)}>
                          {s}
                        </Source>
                      ))}
                    </div>
                  )}
                  <CheminGraphe reponse={e.reponse} />
                </div>
              )}
            </div>
          ))}
        </div>

        <form className="copilote__form" onSubmit={envoyer}>
          <label className="sr-only" htmlFor="question">
            Votre question
          </label>
          <textarea
            id="question"
            ref={champ}
            className="input copilote__champ"
            rows={2}
            maxLength={1000}
            placeholder="Ex. : quelle TVA pour la porte d'entrée chêne massif chez les Martin, maison de 1950 ?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={raccourci}
            disabled={enCours}
          />
          <button className="btn btn--primary" type="submit" disabled={enCours || !question.trim()}>
            <Send aria-hidden />
            Demander
          </button>
        </form>
        <p className="copilote__meta">
          Le copilote ne calcule pas les prix des devis : le pré-devis s'en charge, et Bruno valide avant tout envoi.
        </p>
      </Card>
    </>
  )
}
