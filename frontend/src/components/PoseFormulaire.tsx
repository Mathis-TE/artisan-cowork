/** Formulaire d'ajout ou de modification d'une pose (page Planning). */
import { useState, type FormEvent } from 'react'
import { planning, versPoseIn, type FormulairePose } from '../api/planning'
import { Alert, Card } from './ui'

const champs: { cle: Exclude<keyof FormulairePose, 'affaireId'>; label: string; requis?: boolean; large?: boolean }[] = [
  { cle: 'semaine', label: 'Semaine (vide = à planifier)' },
  { cle: 'jour', label: 'Jour' },
  { cle: 'equipe', label: 'Équipe' },
  { cle: 'clientNom', label: 'Client', requis: true },
  { cle: 'adresse', label: 'Adresse', large: true },
  { cle: 'ouvrage', label: 'Ouvrage', requis: true, large: true },
  { cle: 'heuresPrevues', label: 'Heures prévues', requis: true },
  { cle: 'heuresReelles', label: 'Heures réelles (après la pose)' },
  { cle: 'noteIncident', label: 'Incident (« SAV » pour un retour)', large: true },
]

/** Ajout (id null) ou modification d'une pose : planifier, puis saisir les heures réelles une fois posée. */
export function PoseFormulaire({ id, initial, onFini }: { id: number | null; initial: FormulairePose; onFini: (enregistre: boolean) => void }) {
  const [f, setF] = useState(initial)
  const [erreur, setErreur] = useState<string | null>(null)
  const [enCours, setEnCours] = useState(false)

  async function agir(action: () => Promise<unknown>) {
    setErreur(null)
    setEnCours(true)
    try {
      await action()
      onFini(true)
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnCours(false)
    }
  }

  function envoyer(e: FormEvent) {
    e.preventDefault()
    const p = versPoseIn(f)
    agir(() => (id === null ? planning.ajouter(p) : planning.modifier(id, p)))
  }

  return (
    <div style={{ marginBottom: 'var(--space-4)' }}>
      <Card title={id === null ? 'Nouvelle pose' : `Pose : ${initial.ouvrage} (${initial.clientNom})`}>
        <form className="form-ligne" onSubmit={envoyer} aria-label={id === null ? 'Nouvelle pose' : 'Modifier la pose'}>
          {champs.map(({ cle, label, requis, large }) => (
            <div className="field" key={cle} style={large ? { flex: '1 1 220px' } : undefined}>
              <label htmlFor={`pose-${cle}`}>{label}</label>
              <input
                id={`pose-${cle}`}
                className="input"
                required={requis}
                inputMode={cle.startsWith('heures') ? 'decimal' : undefined}
                value={f[cle]}
                onChange={(e) => setF({ ...f, [cle]: e.target.value })}
              />
            </div>
          ))}
          <button className="btn btn--primary" type="submit" disabled={enCours}>
            {enCours ? 'Enregistrement…' : 'Enregistrer'}
          </button>
          {id !== null && (
            <button
              className="btn btn--ghost"
              type="button"
              disabled={enCours}
              onClick={() => window.confirm('Supprimer cette pose ?') && agir(() => planning.supprimer(id))}
            >
              Supprimer
            </button>
          )}
          <button className="btn btn--ghost" type="button" onClick={() => onFini(false)}>
            Annuler
          </button>
        </form>
        {erreur && (
          <Alert tone="danger" title="Enregistrement refusé">
            {erreur}
          </Alert>
        )}
      </Card>
    </div>
  )
}
