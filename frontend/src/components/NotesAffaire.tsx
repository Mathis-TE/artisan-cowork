/** Bloc des notes d'une affaire, sur la fiche client. C'est de ces notes que le copilote tire le devis. */
import { useState, type ChangeEvent } from 'react'
import { Camera, FileText, Keyboard, Mic, Pencil, Trash2 } from 'lucide-react'
import { Alert, Badge } from './ui'
import { affaires as api, ORIGINES, type Note, type OrigineNote } from '../api/affaires'
import { formatDate } from '../lib/format'

type Onglet = 'saisie' | 'fichier' | 'photo' | 'vocal'

/** Notes d'une affaire : liste, modification, et ajout par saisie, fichier texte, photo ou voix. */
export function NotesAffaire({
  affaireId,
  notes,
  onChange,
  ajoutMedia,
}: {
  affaireId: number
  notes: Note[]
  onChange: () => void
  /** Ajout par photo ou voix (tâche 8) : rendu dans l'onglet correspondant. */
  ajoutMedia?: (onglet: 'photo' | 'vocal', proposer: (texte: string, fichier: string) => void) => React.ReactNode
}) {
  const [onglet, setOnglet] = useState<Onglet>('saisie')
  const [texte, setTexte] = useState('')
  const [fichier, setFichier] = useState<string | undefined>()
  const [origine, setOrigine] = useState<OrigineNote>('saisie')
  const [erreur, setErreur] = useState<string | null>(null)
  const [edition, setEdition] = useState<{ id: number; texte: string } | null>(null)

  async function agir(action: () => Promise<unknown>) {
    setErreur(null)
    try {
      await action()
      onChange()
    } catch (e) {
      setErreur((e as Error).message)
    }
  }

  function proposer(t: string, nomFichier: string, o: OrigineNote) {
    setTexte(t)
    setFichier(nomFichier)
    setOrigine(o)
  }

  async function lireFichier(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (f) proposer(await f.text(), f.name, 'fichier')
  }

  async function ajouter() {
    await agir(() => api.ajouterNote(affaireId, texte.trim(), onglet === 'saisie' ? 'saisie' : origine, fichier))
    setTexte('')
    setFichier(undefined)
  }

  const onglets: { code: Onglet; label: string; icon: typeof Mic }[] = [
    { code: 'saisie', label: 'Saisie', icon: Keyboard },
    { code: 'fichier', label: 'Fichier texte', icon: FileText },
    { code: 'photo', label: 'Photo', icon: Camera },
    { code: 'vocal', label: 'Vocal', icon: Mic },
  ]

  return (
    <div className="notes">
      {notes.length === 0 && <p className="muted">Aucune note pour cette affaire.</p>}
      <ol className="notes__liste">
        {notes.map((n) => (
          <li key={n.id} className="note">
            <div className="note__meta">
              <Badge plain>{ORIGINES[n.origine]}</Badge>
              <span className="muted">
                {formatDate(n.cree_le.slice(0, 10))}
                {n.fichier ? ` · ${n.fichier}` : ''}
              </span>
              <span className="note__actions">
                <button className="btn btn--ghost btn--sm" aria-label="Modifier la note" onClick={() => setEdition({ id: n.id, texte: n.texte })}>
                  <Pencil aria-hidden />
                </button>
                <button
                  className="btn btn--ghost btn--sm"
                  aria-label="Supprimer la note"
                  onClick={() => window.confirm('Supprimer cette note ?') && agir(() => api.supprimerNote(n.id))}
                >
                  <Trash2 aria-hidden />
                </button>
              </span>
            </div>
            {edition?.id === n.id ? (
              <div className="stack">
                <textarea
                  className="input"
                  aria-label="Texte de la note"
                  rows={5}
                  value={edition.texte}
                  onChange={(e) => setEdition({ id: n.id, texte: e.target.value })}
                />
                <div className="row">
                  <button
                    className="btn btn--primary btn--sm"
                    disabled={!edition.texte.trim()}
                    onClick={async () => {
                      await agir(() => api.modifierNote(n.id, edition.texte))
                      setEdition(null)
                    }}
                  >
                    Enregistrer
                  </button>
                  <button className="btn btn--secondary btn--sm" onClick={() => setEdition(null)}>
                    Annuler
                  </button>
                </div>
              </div>
            ) : (
              <p className="note__texte">{n.texte}</p>
            )}
          </li>
        ))}
      </ol>

      <div className="notes__ajout">
        <div className="tabs" role="tablist" aria-label="Façon d'ajouter une note">
          {onglets.map(({ code, label, icon: Icon }) => (
            <button
              key={code}
              role="tab"
              aria-selected={onglet === code}
              className={onglet === code ? 'tab active' : 'tab'}
              disabled={(code === 'photo' || code === 'vocal') && !ajoutMedia}
              onClick={() => setOnglet(code)}
            >
              <Icon aria-hidden /> {label}
            </button>
          ))}
        </div>
        {onglet === 'fichier' && (
          <input className="input" type="file" accept=".txt,text/plain" aria-label="Fichier texte" onChange={lireFichier} />
        )}
        {(onglet === 'photo' || onglet === 'vocal') &&
          ajoutMedia?.(onglet, (t, f) => proposer(t, f, onglet))}
        <textarea
          className="input"
          aria-label="Nouvelle note"
          rows={4}
          placeholder={onglet === 'saisie' ? 'Ce que vous avez vu ou entendu chez le client…' : 'Le texte apparaît ici : relisez-le avant de l’ajouter.'}
          value={texte}
          onChange={(e) => setTexte(e.target.value)}
        />
        <div className="row">
          <button className="btn btn--primary btn--sm" disabled={!texte.trim()} onClick={ajouter}>
            Ajouter la note
          </button>
        </div>
        {erreur && <Alert tone="danger" title="Action refusée">{erreur}</Alert>}
      </div>
    </div>
  )
}
