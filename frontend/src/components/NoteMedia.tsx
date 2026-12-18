/** Ajout d'une note par photo ou mémo vocal, transformés en texte par le backend (OCR ou Whisper). */
import { useRef, useState, type ChangeEvent } from 'react'
import { Camera, Mic, Square } from 'lucide-react'
import { Alert } from './ui'
import { medias } from '../api/affaires'

/** Photo (OCR) ou mémo vocal (transcription) : le texte obtenu est proposé dans la zone de note, à relire. */
export function NoteMedia({
  affaireId,
  type,
  proposer,
}: {
  affaireId: number
  type: 'photo' | 'vocal'
  proposer: (texte: string, fichier: string) => void
}) {
  const [etat, setEtat] = useState<'pret' | 'enregistrement' | 'lecture'>('pret')
  const [erreur, setErreur] = useState<string | null>(null)
  const enregistreur = useRef<MediaRecorder | null>(null)

  async function traiter(appel: () => Promise<{ texte: string; fichier: string }>) {
    setEtat('lecture')
    setErreur(null)
    try {
      const r = await appel()
      proposer(r.texte, r.fichier)
    } catch (e) {
      setErreur((e as Error).message)
    } finally {
      setEtat('pret')
    }
  }

  function photo(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (f) traiter(() => medias.lirePhoto(affaireId, f))
    e.target.value = ''
  }

  async function demarrer() {
    setErreur(null)
    try {
      const flux = await navigator.mediaDevices.getUserMedia({ audio: true })
      const morceaux: Blob[] = []
      const rec = new MediaRecorder(flux)
      rec.ondataavailable = (ev) => morceaux.push(ev.data)
      rec.onstop = () => {
        flux.getTracks().forEach((t) => t.stop())
        traiter(() => medias.transcrire(affaireId, new Blob(morceaux, { type: rec.mimeType || 'audio/webm' })))
      }
      rec.start()
      enregistreur.current = rec
      setEtat('enregistrement')
    } catch {
      setErreur('Micro inaccessible : autorisez-le dans le navigateur.')
    }
  }

  return (
    <div className="stack">
      {type === 'photo' ? (
        <label className="btn btn--secondary btn--sm" style={{ alignSelf: 'flex-start' }}>
          <Camera aria-hidden /> {etat === 'lecture' ? 'Lecture de la photo…' : 'Prendre ou choisir une photo'}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            hidden
            aria-label="Photo de la note"
            disabled={etat !== 'pret'}
            onChange={photo}
          />
        </label>
      ) : etat === 'enregistrement' ? (
        <button className="btn btn--danger btn--sm" style={{ alignSelf: 'flex-start' }} onClick={() => enregistreur.current?.stop()}>
          <Square aria-hidden /> Arrêter
        </button>
      ) : (
        <button className="btn btn--secondary btn--sm" style={{ alignSelf: 'flex-start' }} disabled={etat !== 'pret'} onClick={demarrer}>
          <Mic aria-hidden /> {etat === 'lecture' ? 'Transcription…' : 'Enregistrer'}
        </button>
      )}
      {erreur && <Alert tone="danger" title="Lecture impossible">{erreur}</Alert>}
    </div>
  )
}
