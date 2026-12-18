/** Factures fournisseurs (route /factures) : scan d'une facture, contrôle du calcul et des prix négociés. */
import { Fragment, useRef, useState, type ChangeEvent } from 'react'
import { ChevronDown, ChevronRight, ReceiptText, ScanLine } from 'lucide-react'
import { Alert, Badge, Card, EtatChargement, PageHeader } from '../components/ui'
import { metier, type FactureScannee } from '../api/metier'
import { useApi } from '../api/useApi'
import { formatDate, formatEur, formatNombre } from '../lib/format'
import { statutPaiement } from '../lib/labels'

const ecart = (pct: number | null) => (pct === null ? '—' : `${pct > 0 ? '+' : ''}${formatNombre(pct)} %`)

/** Liste des factures scannées et envoi d'un nouveau scan. */
export function Factures() {
  const liste = useApi(metier.factures)
  const [ouverte, setOuverte] = useState<number | null>(null)
  const [scan, setScan] = useState<{ enCours: boolean; erreur?: string; derniere?: FactureScannee }>({ enCours: false })
  const champ = useRef<HTMLInputElement>(null)

  async function scanner(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    setScan({ enCours: true })
    try {
      const facture = await metier.scanner(f)
      setScan({ enCours: false, derniere: facture })
      setOuverte(facture.id)
      liste.recharger()
    } catch (err) {
      setScan({ enCours: false, erreur: (err as Error).message })
    }
  }

  const factures = liste.data ?? []

  return (
    <>
      <PageHeader
        eyebrow="Achats"
        title="Factures fournisseurs"
        description="Photographiez une facture : le copilote la lit, le calcul et les prix sont contrôlés par rapport à vos tarifs négociés."
        actions={
          <>
            <input ref={champ} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" hidden aria-label="Photo de la facture" onChange={scanner} />
            <button className="btn btn--primary" disabled={scan.enCours} onClick={() => champ.current?.click()}>
              <ScanLine aria-hidden /> {scan.enCours ? 'Lecture de la facture…' : 'Scanner une facture'}
            </button>
          </>
        }
      />
      {scan.erreur && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone="danger" title="Lecture impossible">{scan.erreur}</Alert>
        </div>
      )}
      {scan.derniere && (
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Alert tone={scan.derniere.calcul_juste ? 'success' : 'warning'} title={`Facture ${scan.derniere.numero_facture} lue (${scan.derniere.fournisseur_nom})`}>
            {scan.derniere.calcul_juste
              ? 'Le total correspond à la somme des lignes.'
              : 'Le total ne correspond pas à la somme des lignes : à vérifier, la facture n’est pas passée en comptabilité.'}
            {scan.derniere.comptabilisee === 'scan' && ' Passée au journal des achats (comptabilité mise à jour).'}
            {scan.derniere.comptabilisee === 'export' && ' Déjà saisie par le cabinet comptable.'}
            {scan.derniere.ecart_accord_pct !== null && ` Plus grand écart de prix : ${ecart(scan.derniere.ecart_accord_pct)}.`}
          </Alert>
        </div>
      )}
      <Card title="Factures lues" icon={<ReceiptText aria-hidden />} flush>
        <EtatChargement chargement={liste.chargement && !liste.data} erreur={liste.erreur} recharger={liste.recharger} />
        {liste.data && factures.length === 0 && <div className="empty">Aucune facture : scannez la première.</div>}
        {factures.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th aria-label="Détail" />
                  <th>N°</th>
                  <th>Fournisseur</th>
                  <th>Date</th>
                  <th className="right">Total HT</th>
                  <th>Mention</th>
                  <th>Règlement</th>
                  <th>Calcul</th>
                  <th className="right" title="Plus grand écart de prix unitaire par rapport au prix d'achat négocié">Écart tarif</th>
                  <th>Compta</th>
                </tr>
              </thead>
              <tbody>
                {factures.map((f) => (
                  <Fragment key={f.id}>
                    <tr>
                      <td>
                        <button className="btn btn--ghost btn--sm" aria-label={`Détail ${f.numero_facture}`} onClick={() => setOuverte(ouverte === f.id ? null : f.id)}>
                          {ouverte === f.id ? <ChevronDown aria-hidden /> : <ChevronRight aria-hidden />}
                        </button>
                      </td>
                      <td className="mono">{f.numero_facture}</td>
                      <td><strong>{f.fournisseur_nom}</strong></td>
                      <td className="num">{formatDate(f.date_facture)}</td>
                      <td className="right num">{formatEur(f.total_ht)}</td>
                      <td>{f.mention_manuscrite ? <span className="handwritten">« {f.mention_manuscrite} »</span> : <span className="muted">—</span>}</td>
                      <td><Badge tone={statutPaiement[f.statut_paiement].tone}>{statutPaiement[f.statut_paiement].label}</Badge></td>
                      <td>{f.calcul_juste ? <Badge tone="success" plain>Juste</Badge> : <Badge tone="danger" plain>Erreur</Badge>}</td>
                      <td className="right num">{ecart(f.ecart_accord_pct)}</td>
                      <td>
                        {f.comptabilisee === 'export' ? (
                          <Badge tone="success" plain>Saisie par le cabinet</Badge>
                        ) : f.comptabilisee === 'scan' ? (
                          <Badge tone="info" plain>Passée depuis le scan</Badge>
                        ) : (
                          <Badge tone="warning" plain>Hors compta</Badge>
                        )}
                      </td>
                    </tr>
                    {ouverte === f.id && (
                      <tr>
                        <td />
                        <td colSpan={9}>
                          <table className="table">
                            <thead>
                              <tr>
                                <th>Réf. facture</th>
                                <th>Réf. catalogue</th>
                                <th>Désignation</th>
                                <th className="right">Qté</th>
                                <th className="right">PU HT</th>
                                <th className="right">Écart / tarif</th>
                              </tr>
                            </thead>
                            <tbody>
                              {f.lignes.map((l, i) => (
                                <tr key={i}>
                                  <td className="mono">{l.ref_fournisseur_brute}</td>
                                  <td className="mono">{l.produit_ref_canonique ?? <Badge tone="warning" plain>Hors catalogue</Badge>}</td>
                                  <td>{l.designation}</td>
                                  <td className="right num">{l.quantite}</td>
                                  <td className="right num">{formatEur(l.pu_ht_facture)}</td>
                                  <td className="right num">{l.ecart_accord_ht === null ? '—' : `${l.ecart_accord_ht > 0 ? '+' : ''}${formatEur(l.ecart_accord_ht)}`}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
