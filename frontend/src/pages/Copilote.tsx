import { Fragment, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { MessageSquare, RotateCcw, Send, Sparkles } from 'lucide-react'
import { Alert, Card, PageHeader } from '../components/ui'
import { api, type MessageCopilote, type ReponseCopilote } from '../api/client'

const SUGGESTIONS = [
  'Quelle TVA pour la baie alu coulissante K-Line chez les Gaudin ? Maison de 1978.',
  'Le volet roulant solaire Bubendorff peut-il passer à 5,5 % ?',
  "Quels fournisseurs ont un accord en vigueur aujourd'hui ?",
  'Chantier au 3e étage sans ascenseur : quelle majoration de pose ?',
]

interface Echange {
  question: string
  reponse?: ReponseCopilote
  erreur?: string
}

/** Rendu sobre du texte : paragraphes, puces et **gras**, sans HTML injecté. */
function TexteReponse({ texte }: { texte: string }) {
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
        description="Posez vos questions sur le catalogue produits, les règles RGE et TVA, et les accords fournisseurs."
        actions={
          echanges.length > 0 && (
            <button className="btn btn--secondary" onClick={() => setEchanges([])} disabled={enCours}>
              <RotateCcw aria-hidden />
              Nouvelle conversation
            </button>
          )
        }
      />

      <Card
        title="Assistant métier"
        subtitle="Réponses instantanées basées sur votre référentiel Ateliers Michel"
        icon={<MessageSquare aria-hidden />}
      >
        <div className="copilote" aria-live="polite">
          {echanges.length === 0 && (
            <div className="copilote__vide">
              <p>Questions fréquentes pour démarrer :</p>
              <div className="copilote__suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} type="button" className="copilote__suggestion-card" onClick={() => void poser(s)}>
                    <Sparkles aria-hidden />
                    <span>{s}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {echanges.map((e, i) => (
            <div key={i} className="copilote__echange">
              <div className="copilote__question">{e.question}</div>
              {!e.reponse && !e.erreur && (
                <div className="copilote__attente" role="status">
                  <span className="ai-badge" aria-hidden>
                    <Sparkles />
                  </span>
                  <span>Recherche en cours…</span>
                </div>
              )}
              {e.erreur && (
                <Alert tone="danger" title="Le copilote n'a pas pu répondre">
                  {e.erreur}
                </Alert>
              )}
              {e.reponse && (
                <div className="copilote__reponse-wrap">
                  <span className="ai-badge" aria-hidden>
                    <Sparkles />
                  </span>
                  <div className="copilote__reponse">
                    <TexteReponse texte={e.reponse.reponse} />
                    {e.reponse.alertes.map((a) => (
                      <Alert key={a} tone="warning" title="Point d'attention">
                        {a}
                      </Alert>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        <form className="copilote__composer" onSubmit={envoyer}>
          <label className="sr-only" htmlFor="question">
            Votre question
          </label>
          <textarea
            id="question"
            name="question"
            ref={champ}
            className="copilote__champ"
            rows={2}
            maxLength={1000}
            placeholder="Ex. : quelle TVA pour la porte d'entrée chêne massif chez les Martin, maison de 1950 ?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={raccourci}
            disabled={enCours}
          />
          <div className="copilote__composer-foot">
            <p className="copilote__meta">
              Le copilote ne calcule pas les prix des devis : le pré-devis s'en charge, et Bruno valide avant tout envoi.
            </p>
            <button className="btn btn--primary" type="submit" disabled={enCours || !question.trim()}>
              <Send aria-hidden />
              Demander
            </button>
          </div>
        </form>
      </Card>
    </>
  )
}
