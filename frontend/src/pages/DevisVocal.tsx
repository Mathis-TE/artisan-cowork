import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AudioLines, Check, FileDown, Mic, Pencil, RefreshCw, ScanSearch, Square, Upload } from 'lucide-react'
import { Alert, Badge, Card, PageHeader, Source } from '../components/ui'
import { api, type DevisVocal as Resultat } from '../api/client'
import { formatEur } from '../lib/format'

type Phase = 'attente' | 'enregistrement' | 'transcription' | 'redaction' | 'fini'

const ETAPES = ['Mémo vocal', 'Transcription', 'Rédaction du devis', 'Validation Bruno']

const etapeDe = (phase: Phase): number =>
  ({ attente: 0, enregistrement: 0, transcription: 1, redaction: 2, fini: 3 })[phase]

/** Format d'enregistrement accepté par le navigateur et par Whisper. */
function formatMicro(): { mime: string; extension: string } {
  for (const [mime, extension] of [['audio/webm', 'webm'], ['audio/ogg', 'ogg'], ['audio/mp4', 'm4a']] as const)
    if (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(mime)) return { mime, extension }
  return { mime: '', extension: 'webm' }
}

export function DevisVocal() {
  const [phase, setPhase] = useState<Phase>('attente')
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [transcription, setTranscription] = useState('')
  const [modeleStt, setModeleStt] = useState<string | null>(null)
  const [resultat, setResultat] = useState<Resultat | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [duree, setDuree] = useState(0)
  const enregistreur = useRef<MediaRecorder | null>(null)
  const minuteur = useRef<number | null>(null)

  useEffect(() => () => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
  }, [audioUrl])

  useEffect(() => () => {
    enregistreur.current?.stream.getTracks().forEach((p) => p.stop())
    if (minuteur.current) window.clearInterval(minuteur.current)
  }, [])

  const occupe = phase === 'transcription' || phase === 'redaction'

  async function rediger(texte: string, modele: string | null) {
    setPhase('redaction')
    // Régénération : le brouillon précédent, jamais envoyé, est remplacé.
    const ancien = resultat?.devis
    if (ancien && ancien.statut === 'brouillon' && !ancien.valide) await api.supprimerDevis(ancien.numero).catch(() => {})
    setResultat(await api.devisVocal(texte, modele))
    setPhase('fini')
  }

  async function traiter(audio: Blob, nomFichier: string) {
    setErreur(null)
    setResultat(null)
    setAudioUrl(URL.createObjectURL(audio))
    setPhase('transcription')
    try {
      const t = await api.transcrireMemo(audio, nomFichier)
      setTranscription(t.transcription)
      setModeleStt(t.modele_stt)
      await rediger(t.transcription, t.modele_stt)
    } catch (e) {
      setErreur((e as Error).message)
      setPhase('attente')
    }
  }

  async function regenerer() {
    setErreur(null)
    try {
      await rediger(transcription, modeleStt)
    } catch (e) {
      setErreur((e as Error).message)
      setPhase('fini')
    }
  }

  async function demarrer() {
    setErreur(null)
    try {
      const flux = await navigator.mediaDevices.getUserMedia({ audio: true })
      const { mime, extension } = formatMicro()
      const rec = new MediaRecorder(flux, mime ? { mimeType: mime } : undefined)
      const morceaux: Blob[] = []
      rec.ondataavailable = (e) => e.data.size && morceaux.push(e.data)
      rec.onstop = () => {
        flux.getTracks().forEach((p) => p.stop())
        if (minuteur.current) window.clearInterval(minuteur.current)
        traiter(new Blob(morceaux, { type: rec.mimeType || mime }), `memo.${extension}`)
      }
      enregistreur.current = rec
      rec.start()
      setDuree(0)
      minuteur.current = window.setInterval(() => setDuree((d) => d + 1), 1000)
      setPhase('enregistrement')
    } catch {
      setErreur("Micro inaccessible : autorisez-le dans le navigateur, ou importez un fichier audio.")
    }
  }

  const devis = resultat?.devis ?? null
  const mmss = `${Math.floor(duree / 60)}:${String(duree % 60).padStart(2, '0')}`

  return (
    <>
      <PageHeader
        eyebrow="Pré-devis · mémo vocal"
        title="Devis depuis un mémo vocal"
        description="Le commercial dicte sa visite. Whisper la transcrit, un LLM en tire les produits du catalogue et les contraintes du chantier, puis le moteur chiffre le devis. Il est enregistré en brouillon : rien ne part sans la validation de Bruno."
        actions={
          devis && (
            <>
              <Link to={`/pre-devis/${encodeURIComponent(devis.numero)}`} className="btn btn--secondary">
                <Pencil aria-hidden /> Modifier
              </Link>
              <Link to={`/devis/${encodeURIComponent(devis.numero)}`} className="btn btn--primary">
                <FileDown aria-hidden /> Voir le devis / PDF
              </Link>
            </>
          )
        }
      />

      <ol className="stepper" aria-label="Avancement">
        {ETAPES.map((e, i) => {
          const etape = etapeDe(phase)
          return (
            <li key={e} className={i < etape ? 'done' : i === etape ? 'current' : ''}>
              <span className="stepper__dot">{i < etape ? <Check aria-hidden /> : i + 1}</span>
              {e}
            </li>
          )
        })}
      </ol>

      {erreur && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="danger" title="Traitement interrompu">{erreur}</Alert>
        </div>
      )}

      <div className="grid grid--devis">
        <div className="stack">
          <Card title="Mémo vocal" icon={<Mic aria-hidden />} action={<Source>POST /api/vocal/transcrire</Source>}>
            <div className="stack">
              <div className="row">
                {phase === 'enregistrement' ? (
                  <button className="btn btn--primary" onClick={() => enregistreur.current?.stop()}>
                    <Square aria-hidden /> Arrêter ({mmss})
                  </button>
                ) : (
                  <button className="btn btn--primary" onClick={demarrer} disabled={occupe}>
                    <Mic aria-hidden /> Enregistrer
                  </button>
                )}
                <label className={`btn btn--secondary${occupe || phase === 'enregistrement' ? ' is-disabled' : ''}`}>
                  <Upload aria-hidden /> Importer un fichier
                  <input
                    type="file"
                    accept="audio/*,.m4a,.mp3,.wav,.webm,.ogg"
                    hidden
                    disabled={occupe || phase === 'enregistrement'}
                    onChange={(e) => {
                      const f = e.target.files?.[0]
                      if (f) traiter(f, f.name)
                      e.target.value = ''
                    }}
                  />
                </label>
              </div>
              {audioUrl && <audio controls src={audioUrl} style={{ width: '100%' }} />}
              <p className="muted" style={{ fontSize: 'var(--text-xs)', margin: 0 }}>
                mp3, m4a, wav, webm, ogg · 25 Mo maximum. Le mémo est envoyé au service de transcription configuré
                (Whisper sur Groq par défaut).
              </p>
            </div>
          </Card>

          <Card
            title="Transcription"
            icon={<AudioLines aria-hidden />}
            action={modeleStt ? <Source>{modeleStt}</Source> : undefined}
          >
            {phase === 'transcription' ? (
              <div className="empty">Transcription en cours…</div>
            ) : transcription ? (
              <div className="stack">
                <textarea
                  className="input"
                  rows={8}
                  value={transcription}
                  onChange={(e) => setTranscription(e.target.value)}
                  aria-label="Transcription du mémo, modifiable"
                />
                <div className="row">
                  <button className="btn btn--secondary" onClick={regenerer} disabled={occupe || !transcription.trim()}>
                    <RefreshCw aria-hidden /> Régénérer le devis
                  </button>
                  <span className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                    Corrigez un mot mal compris puis régénérez : le brouillon précédent est remplacé.
                  </span>
                </div>
              </div>
            ) : (
              <div className="empty">Enregistrez ou importez un mémo pour commencer.</div>
            )}
          </Card>
        </div>

        <div className="stack">
          <Card
            title="Ce que le LLM a compris"
            icon={<ScanSearch aria-hidden />}
            flush
            action={resultat ? <Source>{resultat.modeleLlm}</Source> : <Source>POST /api/vocal/devis</Source>}
          >
            {phase === 'redaction' && <div className="empty">Rédaction du pré-devis…</div>}
            {!resultat && phase !== 'redaction' && <div className="empty">—</div>}
            {resultat && phase !== 'redaction' && (
              <>
                <dl className="facts">
                  <dt>Client</dt>
                  <dd>{resultat.client}</dd>
                  <dt>Ville</dt>
                  <dd>{resultat.ville || <Badge tone="warning" plain>À confirmer</Badge>}</dd>
                  <dt>Logement</dt>
                  <dd>
                    {resultat.localPro ? 'Local professionnel' : resultat.logementPlus2ans ? 'Plus de 2 ans' : 'Neuf (moins de 2 ans)'}
                  </dd>
                  <dt>Majorations</dt>
                  <dd>
                    {resultat.majorations.length ? (
                      <div className="row">{resultat.majorations.map((m) => <Source key={m} rule>{m}</Source>)}</div>
                    ) : (
                      'Aucune'
                    )}
                  </dd>
                </dl>
                {resultat.lignes.length > 0 && (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Qté</th>
                          <th>Produit du catalogue</th>
                        </tr>
                      </thead>
                      <tbody>
                        {resultat.lignes.map((l, i) => (
                          <tr key={`${l.ref}-${i}`}>
                            <td className="num">{l.quantite}</td>
                            <td>
                              <strong>{l.designation}</strong>
                              <div className="row" style={{ marginTop: 4 }}>
                                <Source>{l.ref}</Source>
                              </div>
                              <div className="muted" style={{ fontSize: 'var(--text-xs)', marginTop: 2 }}>
                                Entendu : « {l.entendu} »
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </Card>

          {resultat && phase !== 'redaction' && resultat.zonesOmbre.length > 0 && (
            <Alert tone="warning" title="À vérifier avant validation">
              <ul className="mentions">
                {resultat.zonesOmbre.map((z) => (
                  <li key={z}>{z}</li>
                ))}
              </ul>
            </Alert>
          )}

          {devis && phase !== 'redaction' && (
            <section className="card guard">
              <div className="guard__head">
                <Check aria-hidden />
                <div>
                  <h3>
                    Devis {devis.numero} enregistré en brouillon · {formatEur(devis.totalTtc)} TTC
                  </h3>
                  <p className="muted">
                    Prix, pose et TVA calculés par le moteur à partir du catalogue. Relisez-le dans l'éditeur, puis
                    validez-le depuis la <Link to="/pre-devis">liste des devis</Link> avant tout envoi.
                  </p>
                </div>
              </div>
            </section>
          )}
        </div>
      </div>
    </>
  )
}
