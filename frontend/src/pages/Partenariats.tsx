/** Référentiel (route /partenariats) : fournisseurs, accords négociés et catalogue, modifiables par Bruno. */
import { useState } from 'react'
import { Boxes, Handshake, Pencil, Plus, Trash2 } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, Kpi, Origine, PageHeader } from '../components/ui'
import { ProduitFormulaire } from '../components/ProduitFormulaire'
import { AccordFormulaire } from '../components/AccordFormulaire'
import { catalogue, depuisProduit, formulaireVide, type FormulaireProduit } from '../api/referentiel'
import { api } from '../api/client'
import { useApi } from '../api/useApi'
import type { Accord, Produit } from '../data/types'
import { formatDate, formatEur, formatNombre, joursAvant } from '../lib/format'
import type { Tone } from '../lib/labels'

/** Seuils d'alerte d'expiration (CDCF module 3). */
function etatAccord(a: Accord): { label: string; tone: Tone; jours: number | null } {
  if (!a.dateFin) return { label: 'Sans accord', tone: 'neutral', jours: null }
  const j = joursAvant(a.dateFin)
  if (!a.actif || j < 0) return { label: 'Expiré', tone: 'danger', jours: j }
  if (j <= 7) return { label: `Critique · J-${j}`, tone: 'danger', jours: j }
  if (j <= 30) return { label: `Renégocier · J-${j}`, tone: 'warning', jours: j }
  if (j <= 60) return { label: `À renouveler · J-${j}`, tone: 'info', jours: j }
  return { label: 'Actif', tone: 'success', jours: j }
}

/** Accords fournisseurs (avec leur échéance) et catalogue des produits. */
export function Partenariats() {
  const [cat, setCat] = useState('Toutes')
  const produits = useApi(api.produits)
  const accords = useApi(api.accords)
  const choix = useApi(catalogue.choix)
  const [edition, setEdition] = useState<{ initial: FormulaireProduit; creation: boolean } | null>(null)
  const [accordEdite, setAccordEdite] = useState<Accord | null>(null)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; texte: string } | null>(null)

  function finEdition(enregistre: boolean) {
    if (enregistre && edition) {
      setMessage({ tone: 'success', texte: `${edition.creation ? 'Produit ajouté' : 'Produit modifié'} : base et graphe du copilote à jour.` })
      produits.recharger()
      accords.recharger()
    }
    setEdition(null)
  }

  async function supprimer(p: Produit) {
    if (!window.confirm(`Supprimer ${p.ref} (${p.designation}) du catalogue ?`)) return
    try {
      await catalogue.supprimer(p.ref)
      setMessage({ tone: 'success', texte: `${p.ref} supprimé : base et graphe du copilote à jour.` })
      produits.recharger()
      accords.recharger()
    } catch (err) {
      setMessage({ tone: 'danger', texte: (err as Error).message })
    }
  }

  const listeProduits = produits.data ?? []
  const listeAccords = accords.data ?? []
  const categories = ['Toutes', ...new Set(listeProduits.map((p) => p.categorie))]
  const liste = cat === 'Toutes' ? listeProduits : listeProduits.filter((p) => p.categorie === cat)

  const actifs = listeAccords.filter((a) => a.actif)
  const remiseMoyenne = actifs.length ? actifs.reduce((s, a) => s + a.remisePct, 0) / actifs.length : 0
  const echeances = actifs
    .filter((a) => a.dateFin && joursAvant(a.dateFin) >= 0)
    .map((a) => ({ a, j: joursAvant(a.dateFin!) }))
    .sort((x, y) => x.j - y.j)
  const prochaine = echeances[0]
  const memeEcheance = prochaine ? echeances.filter((e) => e.a.dateFin === prochaine.a.dateFin).length : 0

  return (
    <>
      <PageHeader
        eyebrow="Référentiel & partenaires"
        title="Fournisseurs, accords et catalogue"
        description="La source de vérité des prix, des remises négociées et des seuils thermiques utilisés pour chaque devis."
      />

      <div className="grid grid--kpi">
        <Kpi label="Accords actifs" value={accords.data ? actifs.length : '—'} foot={`sur ${listeAccords.length} fournisseurs suivis`} />
        <Kpi label="Remise moyenne" value={accords.data ? formatNombre(remiseMoyenne) : '—'} unit="%" foot="Accords actifs uniquement" />
        <Kpi
          label="Prochaine échéance"
          value={prochaine ? prochaine.j : '—'}
          unit={prochaine ? 'jours' : undefined}
          foot={prochaine ? `${formatDate(prochaine.a.dateFin!)} · ${memeEcheance} accord${memeEcheance > 1 ? 's' : ''}` : 'Aucune'}
        />
        <Kpi label="Produits au catalogue" value={produits.data ? listeProduits.length : '—'} foot="Grille_Tarifs_Fournisseurs" />
      </div>

      {accordEdite && (
        <AccordFormulaire
          key={accordEdite.id}
          accord={accordEdite}
          onFini={(ok) => {
            if (ok) {
              setMessage({ tone: 'success', texte: `Accord ${accordEdite.fournisseur} mis à jour : base, alertes et graphe du copilote à jour.` })
              accords.recharger()
            }
            setAccordEdite(null)
          }}
        />
      )}

      <Card
        title="Accords fournisseurs"
        icon={<Handshake aria-hidden />}
        flush
        action={
          <div className="row">
            <Origine api />
          </div>
        }
      >
        <EtatChargement {...accords} />
        {accords.data && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Fournisseur</th>
                  <th className="right">Remise</th>
                  <th>Fin d'accord</th>
                  <th>Échéance</th>
                  <th className="right">Produits</th>
                  <th>Remarque</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {listeAccords.map((a) => {
                  const e = etatAccord(a)
                  const pct = e.jours === null ? 0 : Math.max(0, Math.min(100, 100 - (e.jours / 365) * 100))
                  return (
                    <tr key={a.fournisseur}>
                      <td>
                        <strong>{a.fournisseur}</strong>
                      </td>
                      <td className="right num">{a.remisePct ? `${formatNombre(a.remisePct)} %` : '—'}</td>
                      <td className="num">{a.dateFin ? formatDate(a.dateFin) : '—'}</td>
                      <td style={{ minWidth: 200 }}>
                        <div className="stack" style={{ gap: 6 }}>
                          <Badge tone={e.tone}>{e.label}</Badge>
                          {e.jours !== null && e.jours >= 0 && (
                            <div className="bar" aria-hidden>
                              <span style={{ width: `${pct}%`, background: `var(--color-${e.tone === 'neutral' ? 'brand-accent' : e.tone})` }} />
                            </div>
                          )}
                        </div>
                      </td>
                      <td className="right num">{a.produits}</td>
                      <td className="muted">{a.note ?? ''}</td>
                      <td className="right">
                        <button
                          className="btn btn--ghost btn--sm"
                          aria-label={`Modifier l'accord ${a.fournisseur}`}
                          onClick={() => {
                            setMessage(null)
                            setAccordEdite(a)
                          }}
                        >
                          <Pencil aria-hidden />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {message && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone={message.tone} title={message.tone === 'success' ? 'Catalogue mis à jour' : 'Action refusée'}>
            {message.texte}
          </Alert>
        </div>
      )}

      {edition && choix.data && (
        <ProduitFormulaire key={edition.initial.ref || 'nouveau'} initial={edition.initial} creation={edition.creation} choix={choix.data} onFini={finEdition} />
      )}

      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 'var(--space-3)' }}>
        <button
          className="btn btn--primary btn--sm"
          disabled={!choix.data}
          onClick={() => {
            setMessage(null)
            setEdition({ initial: formulaireVide, creation: true })
          }}
        >
          <Plus aria-hidden /> Ajouter un produit
        </button>
      </div>

      <Card
        title="Catalogue produits"
        icon={<Boxes aria-hidden />}
        flush
        action={
          <div className="tabs" role="tablist" aria-label="Catégorie">
            {categories.map((c) => (
              <button key={c} role="tab" aria-selected={cat === c} className={cat === c ? 'tab active' : 'tab'} onClick={() => setCat(c)}>
                {c}
              </button>
            ))}
          </div>
        }
      >
        <EtatChargement {...produits} />
        {produits.data && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Référence</th>
                  <th>Désignation</th>
                  <th>Fournisseur</th>
                  <th className="right">Achat HT</th>
                  <th className="right">Coef.</th>
                  <th className="right">Vente HT</th>
                  <th className="right">Pose</th>
                  <th className="right">Uw / ΔR</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {liste.map((p) => (
                  <tr key={p.ref}>
                    <td className="mono">{p.ref}</td>
                    <td>
                      <strong>{p.designation}</strong>
                      <div className="muted" style={{ fontSize: 'var(--text-xs)' }}>
                        {p.dimensions} cm · {p.source}
                      </div>
                    </td>
                    <td>{p.fournisseur}</td>
                    <td className="right num">{formatEur(p.prixAchatHt)}</td>
                    <td className="right num">{formatNombre(p.coefMarge)}</td>
                    <td className="right num">
                      <strong>{formatEur(p.prixAchatHt * p.coefMarge)}</strong>
                    </td>
                    <td className="right num">
                      {formatNombre(p.tempsPoseH)} h · {formatNombre(p.tauxHorairePose)} €
                    </td>
                    <td className="right num">{p.uw === null ? '—' : formatNombre(p.uw)}</td>
                    <td className="right" style={{ whiteSpace: 'nowrap' }}>
                      <button
                        className="btn btn--ghost btn--sm"
                        aria-label={`Modifier ${p.ref}`}
                        onClick={() => {
                          setMessage(null)
                          setEdition({ initial: depuisProduit(p), creation: false })
                        }}
                      >
                        <Pencil aria-hidden />
                      </button>
                      <button className="btn btn--ghost btn--sm" aria-label={`Supprimer ${p.ref}`} onClick={() => supprimer(p)}>
                        <Trash2 aria-hidden />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
