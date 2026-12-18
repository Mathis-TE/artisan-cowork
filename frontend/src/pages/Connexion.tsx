/** Page de connexion, affichée par <Garde> tant que Bruno n'est pas connecté. */
import { useEffect, useState, type FormEvent } from 'react'
import { LogIn } from 'lucide-react'
import { auth } from '../api/auth'
import { Logo } from '../components/Logo'
import { Alert } from '../components/ui'

/** Page de connexion de Bruno, seul compte de l'application. */
export function Connexion({ expiree, onConnecte }: { expiree: boolean; onConnecte: () => void }) {
  const [utilisateur, setUtilisateur] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [erreur, setErreur] = useState<string | null>(null)
  const [enCours, setEnCours] = useState(false)

  useEffect(() => {
    document.title = 'Connexion · Ateliers Michel'
  }, [])

  async function envoyer(e: FormEvent) {
    e.preventDefault()
    setEnCours(true)
    setErreur(null)
    try {
      await auth.connecter(utilisateur, motDePasse)
      setMotDePasse('')
      onConnecte()
    } catch (err) {
      setErreur((err as Error).message)
    } finally {
      setEnCours(false)
    }
  }

  return (
    <main className="connexion">
      <form className="connexion__carte" onSubmit={envoyer}>
        <div className="connexion__marque">
          <Logo size={44} />
          <div>
            <strong>Ateliers Michel</strong>
            <small>Copilote</small>
          </div>
        </div>
        <h1>Connexion</h1>
        {expiree && !erreur && <Alert tone="info" title="Votre session a expiré : reconnectez-vous." />}
        {erreur && <Alert tone="danger" title={erreur} />}
        <div className="field">
          <label htmlFor="utilisateur">Identifiant</label>
          <input
            id="utilisateur"
            className="input"
            autoComplete="username"
            autoFocus
            required
            value={utilisateur}
            onChange={(e) => setUtilisateur(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="mot-de-passe">Mot de passe</label>
          <input
            id="mot-de-passe"
            className="input"
            type="password"
            autoComplete="current-password"
            required
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
          />
        </div>
        <button className="btn btn--primary" type="submit" disabled={enCours}>
          <LogIn aria-hidden /> {enCours ? 'Connexion…' : 'Se connecter'}
        </button>
      </form>
    </main>
  )
}
