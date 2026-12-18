/** Liste des devis enregistrés (route /pre-devis) : statut, attestation TVA, relances. */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, FileDown, FilePlus2, FileSignature, NotebookPen, Pencil, Trash2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, Origine, PageHeader } from '../components/ui'
import { api, type DevisEnregistre } from '../api/client'
import { useApi } from '../api/useApi'
import { formatDate, formatEur } from '../lib/format'
import { attestation as libelleAttestation, statutDevis } from '../lib/labels'
import type { Attestation, StatutDevis } from '../data/types'

const STATUTS: StatutDevis[] = ['brouillon', 'envoye', 'en_attente', 'relance', 'signe', 'refuse']
/** Statuts qui supposent le devis parti chez le client : bloqués sans validation, et figent le devis. */
const ENVOYES: StatutDevis[] = ['envoye', 'en_attente', 'relance', 'signe']
const ATTESTATIONS: Attestation[] = ['a_fournir', 'fournie', 'non_fournie']

/** Devis enregistrés, filtrables par statut. Un devis ne passe « envoyé » qu'une fois validé par Bruno. */
export function PreDevisListe() {
  const liste = useApi(api.devis)
  const [erreur, setErreur] = useState<string | null>(null)
  const [enCours, setEnCours] = useState<string | null>(null)

  async function agir(numero: string, action: () => Promise<unknown>) {
    setEnCours(numero)
    setErreur(null)
    try {
      await action()
      liste.recharger()
    } catch (e) {
      setErreur(`${numero} : ${(e as Error).message}`)
    } finally {
      setEnCours(null)
    }
  }

  function supprimer(d: DevisEnregistre) {
    if (window.confirm(`Supprimer le devis ${d.numero} (${d.client}) ? Cette action est définitive.`))
      agir(d.numero, () => api.supprimerDevis(d.numero))
  }

  const devis = liste.data ?? []

  return (
    <>
      <PageHeader
        eyebrow="Pré-devis"
        title="Devis enregistrés"
        description="Les devis se génèrent depuis les notes d'une affaire. La saisie manuelle reste possible pour un cas particulier."
        actions={
          <>
            <Link to="/pre-devis/nouveau" className="btn btn--secondary">
              <FilePlus2 aria-hidden /> Saisie manuelle
            </Link>
            <Link to="/affaires" className="btn btn--primary">
              <NotebookPen aria-hidden /> Devis depuis une affaire
            </Link>
          </>
        }
      />

      {erreur && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="danger" title="Action refusée">{erreur}</Alert>
        </div>
      )}

      <Card
        title="Devis"
        icon={<FileSignature aria-hidden />}
        flush
        action={
          <div className="row">
            <Origine api />
          </div>
        }
      >
        <EtatChargement chargement={liste.chargement && !liste.data} erreur={liste.erreur} recharger={liste.recharger} />
        {liste.data && devis.length === 0 && (
          <div className="empty">
            Aucun devis en base. <Link to="/pre-devis/nouveau">Créer le premier pré-devis</Link>.
          </div>
        )}
        {devis.length > 0 && (
          <div className="table-wrap" style={{ opacity: enCours ? 0.6 : 1, transition: 'opacity 150ms' }}>
            <table className="table">
              <thead>
                <tr>
                  <th>N°</th>
                  <th>Client</th>
                  <th className="right">Total TTC</th>
                  <th>Validation</th>
                  <th>Statut</th>
                  <th>Attestation TVA</th>
                  <th className="right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {devis.map((d) => {
                  const fige = ENVOYES.includes(d.statut)
                  return (
                    <tr key={d.numero}>
                      <td className="num">
                        <Link to={`/devis/${encodeURIComponent(d.numero)}`}>{d.numero}</Link>
                        <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>{formatDate(d.date)}</div>
                      </td>
                      <td>
                        <strong>{d.client}</strong>
                        <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                          {[d.ville, d.objet].filter(Boolean).join(' · ') || '—'}
                        </div>
                        {(d.historique || d.remarque) && (
                          <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                            {d.historique && <Badge plain>Ancien suivi</Badge>} {d.remarque}
                          </div>
                        )}
                      </td>
                      <td className="right num">{formatEur(d.totalTtc)}</td>
                      <td>
                        {d.valide ? (
                          <Badge tone="success">Validé</Badge>
                        ) : (
                          <button
                            className="btn btn--secondary btn--sm"
                            disabled={enCours === d.numero}
                            onClick={() => agir(d.numero, () => api.validerDevis(d.numero))}
                          >
                            <Check aria-hidden /> Valider
                          </button>
                        )}
                      </td>
                      <td>
                        <select
                          className="input"
                          aria-label={`Statut du devis ${d.numero}`}
                          value={d.statut}
                          disabled={enCours === d.numero}
                          onChange={(e) => agir(d.numero, () => api.changerStatut(d.numero, e.target.value as StatutDevis))}
                        >
                          {STATUTS.map((s) => (
                            <option key={s} value={s} disabled={!d.valide && ENVOYES.includes(s)}>
                              {statutDevis[s].label}
                              {d.statut === 'relance' && s === 'relance' && d.relances > 0 ? ` (${d.relances})` : ''}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        {d.attestation === 'non_applicable' ? (
                          <Badge tone="neutral" plain>{libelleAttestation.non_applicable.label}</Badge>
                        ) : (
                          <select
                            className="input"
                            aria-label={`Attestation TVA du devis ${d.numero}`}
                            value={d.attestation}
                            disabled={enCours === d.numero}
                            onChange={(e) =>
                              agir(d.numero, () => api.changerAttestation(d.numero, e.target.value as Attestation))
                            }
                          >
                            {ATTESTATIONS.map((a) => (
                              <option key={a} value={a}>{libelleAttestation[a].label}</option>
                            ))}
                          </select>
                        )}
                      </td>
                      <td className="right">
                        <div className="row" style={{ justifyContent: 'flex-end', flexWrap: 'nowrap' }}>
                          <Link
                            to={`/devis/${encodeURIComponent(d.numero)}`}
                            className="btn btn--ghost btn--sm"
                            title="Document client / PDF"
                          >
                            <FileDown aria-hidden />
                          </Link>
                          {fige ? (
                            <span title="Devis envoyé : il ne se modifie plus">
                              <button className="btn btn--ghost btn--sm" disabled aria-label="Modifier">
                                <Pencil aria-hidden />
                              </button>
                            </span>
                          ) : (
                            <Link
                              to={`/pre-devis/${encodeURIComponent(d.numero)}`}
                              className="btn btn--ghost btn--sm"
                              title="Modifier"
                            >
                              <Pencil aria-hidden />
                            </Link>
                          )}
                          <button
                            className="btn btn--ghost btn--sm"
                            title={fige ? 'Devis envoyé : il ne se supprime pas' : 'Supprimer'}
                            aria-label="Supprimer"
                            disabled={fige || enCours === d.numero}
                            onClick={() => supprimer(d)}
                          >
                            <Trash2 aria-hidden />
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
