/** Formulaire de modification d'un accord fournisseur (page Fournisseurs, accords et catalogue). */
import { useState, type FormEvent } from 'react'
import { catalogue } from '../api/referentiel'
import type { Accord } from '../data/types'
import { Alert, Card } from './ui'

/** Renégociation d'un accord fournisseur : la remise s'applique aux prochains devis et au copilote. */
export function AccordFormulaire({ accord, onFini }: { accord: Accord; onFini: (enregistre: boolean) => void }) {
  const [actif, setActif] = useState(accord.accordActif)
  const [remise, setRemise] = useState(String(accord.remisePct).replace('.', ','))
  const [dateFin, setDateFin] = useState(accord.dateFin ?? '')
  const [note, setNote] = useState(accord.note ?? '')
  const [erreur, setErreur] = useState<string | null>(null)

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    setErreur(null)
    try {
      await catalogue.modifierAccord(accord.id, {
        accord_actif: actif,
        remise_pct: Number(remise.trim().replace(',', '.')),
        date_fin: dateFin || null,
        note,
      })
      onFini(true)
    } catch (err) {
      setErreur((err as Error).message)
    }
  }

  return (
    <div style={{ marginBottom: 'var(--space-4)' }}>
      <Card title={`Accord ${accord.fournisseur}`}>
        <form className="form-ligne" onSubmit={envoyer} aria-label="Modifier l'accord">
          <div className="field">
            <label htmlFor="acc-actif">Accord signé</label>
            <select id="acc-actif" className="input" value={actif ? 'oui' : 'non'} onChange={(e) => setActif(e.target.value === 'oui')}>
              <option value="oui">Oui</option>
              <option value="non">Non</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="acc-remise">Remise (%)</label>
            <input id="acc-remise" className="input" inputMode="decimal" required value={remise} onChange={(e) => setRemise(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="acc-fin">Date de fin</label>
            <input id="acc-fin" className="input" type="date" value={dateFin} onChange={(e) => setDateFin(e.target.value)} />
          </div>
          <div className="field" style={{ flex: '1 1 240px' }}>
            <label htmlFor="acc-note">Note</label>
            <input id="acc-note" className="input" value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
          <button className="btn btn--primary" type="submit">
            Enregistrer
          </button>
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
