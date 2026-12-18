/** Formulaire d'ajout ou de modification d'un produit du catalogue (page Fournisseurs, accords et catalogue). */
import { useState, type FormEvent } from 'react'
import { catalogue, versProduitIn, type ChoixReferentiel, type FormulaireProduit } from '../api/referentiel'
import { Alert, Card } from './ui'

const champsNombre: { cle: keyof FormulaireProduit; label: string; requis: boolean }[] = [
  { cle: 'prixAchatHt', label: 'Prix d’achat HT (€)', requis: true },
  { cle: 'coefMarge', label: 'Coef. de marge', requis: true },
  { cle: 'tempsPoseH', label: 'Temps de pose (h)', requis: true },
  { cle: 'tauxHorairePose', label: 'Taux horaire pose (€)', requis: true },
  { cle: 'uw', label: 'Uw / Ud / ΔR (vide si sans objet)', requis: false },
]

/** Ajout (creation) ou modification d'un produit. L'API met à jour la base et le graphe du copilote ensemble. */
export function ProduitFormulaire({
  initial,
  creation,
  choix,
  onFini,
}: {
  initial: FormulaireProduit
  creation: boolean
  choix: ChoixReferentiel
  onFini: (enregistre: boolean) => void
}) {
  const [f, setF] = useState(initial)
  const [erreur, setErreur] = useState<string | null>(null)
  const [enCours, setEnCours] = useState(false)
  const maj = (cle: keyof FormulaireProduit) => (e: { target: { value: string } }) => setF({ ...f, [cle]: e.target.value })

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    setErreur(null)
    setEnCours(true)
    try {
      const p = versProduitIn(f)
      await (creation ? catalogue.ajouter(p) : catalogue.modifier(p))
      onFini(true)
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnCours(false)
    }
  }

  return (
    <div style={{ marginBottom: 'var(--space-4)' }}>
      <Card title={creation ? 'Nouveau produit' : `Modifier ${initial.ref}`}>
        <form className="form-ligne" onSubmit={envoyer} aria-label={creation ? 'Nouveau produit' : 'Modifier le produit'}>
          <div className="field">
            <label htmlFor="pf-ref">Référence</label>
            <input id="pf-ref" className="input" required disabled={!creation} value={f.ref} onChange={maj('ref')} />
          </div>
          <div className="field">
            <label htmlFor="pf-categorie">Catégorie</label>
            <select id="pf-categorie" className="input" required value={f.categorie} onChange={maj('categorie')}>
              <option value="">Choisir…</option>
              {choix.categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="pf-fournisseur">Fournisseur</label>
            <select id="pf-fournisseur" className="input" required value={f.fournisseur} onChange={maj('fournisseur')}>
              <option value="">Choisir…</option>
              {choix.fournisseurs.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="field" style={{ flex: '1 1 240px' }}>
            <label htmlFor="pf-designation">Désignation</label>
            <input id="pf-designation" className="input" required value={f.designation} onChange={maj('designation')} />
          </div>
          <div className="field">
            <label htmlFor="pf-dimensions">Dimensions (cm)</label>
            <input id="pf-dimensions" className="input" value={f.dimensions} onChange={maj('dimensions')} />
          </div>
          {champsNombre.map(({ cle, label, requis }) => (
            <div className="field" key={cle}>
              <label htmlFor={`pf-${cle}`}>{label}</label>
              <input id={`pf-${cle}`} className="input" inputMode="decimal" required={requis} value={f[cle]} onChange={maj(cle)} />
            </div>
          ))}
          <div className="field" style={{ flex: '1 1 200px' }}>
            <label htmlFor="pf-source">Source (catalogue, devis fournisseur…)</label>
            <input id="pf-source" className="input" value={f.source} onChange={maj('source')} />
          </div>
          <button className="btn btn--primary" type="submit" disabled={enCours}>
            {enCours ? 'Enregistrement…' : 'Enregistrer'}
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
