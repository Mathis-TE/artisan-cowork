/** Panneau du copilote dans l'éditeur de pré-devis : une question sur le devis en cours, réponse sourcée. */
import { useState, type FormEvent } from 'react'
import { MessageSquare, PlusCircle, Send } from 'lucide-react'
import { Alert, Card, Source } from './ui'
import { api, type MessageCopilote, type ReponseCopilote } from '../api/client'
import { CHAMPS_CONTEXTE, libelleContexte, type Brouillon } from '../api/affaires'
import { TexteReponse } from '../pages/Copilote'

const LIMITE = 4000

/** Résumé du devis en cours, donné au copilote comme premier message : il sait de quoi Bruno parle. */
export function contexteDevis(b: Brouillon): string {
  const chantier = CHAMPS_CONTEXTE.filter(({ champ }) => b.contexte[champ] !== null)
    .map(({ champ, label }) => `${label} : ${libelleContexte(b.contexte[champ])}`)
    .join(' ; ')
  const lignes = (b.chiffrage?.lignes ?? []).map(
    (l) =>
      `- ${l.ref_produit} x${l.quantite} (${b.tva_bloquee ? 'TVA À CONFIRMER' : `${l.code_regle_tva}, TVA ${l.taux_tva} %`}` +
      `${l.majorations.length ? `, ${l.majorations.join(', ')}` : ''})`,
  )
  const { local_pro: pro, logement_plus_2ans: ancien } = b.contexte
  const codeTva =
    pro === true ? 'local_professionnel' : ancien === true ? 'logement_plus_2_ans' : ancien === false ? 'logement_moins_2_ans' : null
  const texte = [
    'Devis en cours de revue : ',
    `Chantier : ${chantier || 'non précisé'}.`,
    codeTva
      ? `Pour regle_tva, utilise contexte = ${codeTva} (déjà confirmé par Bruno).`
      : 'Contexte TVA pas encore confirmé : ne donne aucun taux, demande-le.',
    'Lignes :',
    ...lignes,
    ...(b.questions_contexte.length ? [`Questions ouvertes : ${b.questions_contexte.map((q) => q.question).join(' ')}`] : []),
    ...(b.points_a_verifier.length ? [`Points à vérifier : ${b.points_a_verifier.join(' ; ')}`] : []),
  ].join('\n')
  return texte.length > LIMITE ? `${texte.slice(0, LIMITE - 1)}…` : texte
}

interface Echange {
  question: string
  reponse?: ReponseCopilote
  erreur?: string
}

/** Discussion avec le copilote pendant la revue : expliquer un chiffre, ou ajouter une information au devis. */
export function CopiloteDevis({ brouillon, onAjouter }: { brouillon: Brouillon; onAjouter: (texte: string) => void }) {
  const [echanges, setEchanges] = useState<Echange[]>([])
  const [question, setQuestion] = useState('')
  const enAttente = echanges.some((e) => !e.reponse && !e.erreur)

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    const q = question.trim()
    if (!q || enAttente) return
    const historique: MessageCopilote[] = [
      { role: 'user', content: contexteDevis(brouillon) },
      ...echanges
        .filter((x) => x.reponse)
        .slice(-9)
        .flatMap((x): MessageCopilote[] => [
          { role: 'user', content: x.question },
          { role: 'assistant', content: x.reponse!.reponse.slice(0, LIMITE) },
        ]),
    ]
    setQuestion('')
    setEchanges((xs) => [...xs, { question: q }])
    try {
      const reponse = await api.questionCopilote(q, historique)
      setEchanges((xs) => xs.map((x, i) => (i === xs.length - 1 ? { ...x, reponse } : x)))
    } catch (err) {
      setEchanges((xs) => xs.map((x, i) => (i === xs.length - 1 ? { ...x, erreur: (err as Error).message } : x)))
    }
  }

  return (
    <Card title="Discuter avec le copilote" icon={<MessageSquare aria-hidden />}>
      <div className="copilote copilote--devis">
        {echanges.length === 0 && (
          <p className="muted">
            Demandez d’où vient un chiffre (« pourquoi cette TVA ? ») ou signalez un oubli, puis « Ajouter au devis ».
          </p>
        )}
        {echanges.map((e, i) => (
          <div key={i} className="copilote__echange">
            <div className="copilote__question">
              {e.question}
              <button className="btn btn--ghost btn--sm" onClick={() => onAjouter(e.question)}>
                <PlusCircle aria-hidden /> Ajouter au devis
              </button>
            </div>
            {!e.reponse && !e.erreur && <div className="copilote__attente">Le copilote cherche la réponse…</div>}
            {e.erreur && <Alert tone="danger" title="Le copilote n'a pas pu répondre">{e.erreur}</Alert>}
            {e.reponse && (
              <div className="copilote__reponse">
                <TexteReponse texte={e.reponse.reponse} />
                {e.reponse.alertes.map((a) => (
                  <Alert key={a} tone="warning" title="Garde-fou">{a}</Alert>
                ))}
                {e.reponse.sources.length > 0 && (
                  <div className="copilote__sources">
                    {e.reponse.sources.map((s) => (
                      <Source key={s} rule={/^[A-Z]{3}-/.test(s)}>{s}</Source>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
        <form className="copilote__form" onSubmit={envoyer}>
          <input
            className="input copilote__champ"
            aria-label="Question au copilote sur ce devis"
            placeholder="Pourquoi cette TVA ? Il manque 2 volets…"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button className="btn btn--primary btn--sm" type="submit" disabled={!question.trim() || enAttente}>
            <Send aria-hidden /> Envoyer
          </button>
        </form>
      </div>
    </Card>
  )
}
