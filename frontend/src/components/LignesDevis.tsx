/** Tableau des lignes d'un devis assisté (page DevisRevue) : vérification ligne à ligne, ou modification. */
import { useState } from 'react'
import { Pencil, Plus, Trash2, X } from 'lucide-react'
import { Badge, Tva } from './ui'
import {
  JUSTIFICATION_MANUELLE,
  saisieDepuisLignes,
  verifierSaisie,
  type Brouillon,
  type LigneSaisie,
} from '../api/affaires'
import type { Produit } from '../data/types'
import { formatEur, formatNombre } from '../lib/format'

const egal = (a: unknown, b: unknown) => a != null && b != null && Number(a) === Number(b)

/** Lignes du devis proposé : lecture avec cases « Vérifié », ou modification (quantité, prix, temps de pose, lignes
 * ajoutées ou retirées). Les montants affichés viennent toujours du moteur, jamais du navigateur. */
export function LignesDevis({
  brouillon,
  produits,
  verifies,
  modifiees,
  onVerifier,
  edition,
  onEdition,
  onEnregistrer,
  occupe,
}: {
  brouillon: Brouillon
  produits: Produit[]
  verifies: Set<string>
  modifiees: Set<string> // lignes dont Bruno a changé la quantité, le prix ou le temps
  onVerifier: (ref: string) => void
  edition: LigneSaisie[] | null
  onEdition: (lignes: LigneSaisie[] | null) => void
  onEnregistrer: (lignes: LigneSaisie[]) => void
  occupe: boolean
}) {
  const [erreur, setErreur] = useState<string | null>(null)
  const [ajout, setAjout] = useState('')
  const lignes = brouillon.chiffrage?.lignes ?? []
  const extraites = brouillon.extraction.lignes

  if (edition) {
    const presentes = new Set(edition.map((l) => l.ref))
    const changer = (i: number, champ: 'quantite' | 'pu' | 'temps', valeur: string) =>
      onEdition(edition.map((l, j) => (j === i ? { ...l, [champ]: valeur } : l)))
    const ajouter = () => {
      const p = produits.find((x) => x.ref === ajout)
      if (!p) return
      onEdition([...edition, { ref: p.ref, designation: p.designation, quantite: '1', pu: '', temps: '', manuelle: true }])
      setAjout('')
    }
    const enregistrer = () => {
      const e = verifierSaisie(edition)
      setErreur(e)
      if (!e) onEnregistrer(edition)
    }
    return (
      <>
        <div className="table-wrap">
          <table className="table table--edition">
            <thead>
              <tr>
                <th>Produit</th>
                <th className="right">Qté</th>
                <th className="right">PU HT (€)</th>
                <th className="right">Pose (h / unité)</th>
                <th aria-label="Retirer" />
              </tr>
            </thead>
            <tbody>
              {edition.map((l, i) => {
                const c = lignes.find((x) => x.ref_produit === l.ref)
                return (
                  <tr key={l.ref}>
                    <td>
                      {l.designation}
                      <div className="muted">
                        {l.ref} {l.manuelle && <Badge plain>Ajoutée</Badge>}
                      </div>
                    </td>
                    <td className="right">
                      <input
                        className="input input--sm input--nombre"
                        inputMode="numeric"
                        aria-label={`Quantité : ${l.designation}`}
                        value={l.quantite}
                        onChange={(e) => changer(i, 'quantite', e.target.value)}
                      />
                    </td>
                    <td className="right">
                      <input
                        className="input input--sm input--nombre"
                        inputMode="decimal"
                        aria-label={`Prix unitaire HT : ${l.designation}`}
                        placeholder="catalogue"
                        value={l.pu}
                        onChange={(e) => changer(i, 'pu', e.target.value)}
                      />
                      {c?.pu_catalogue_ht != null && (
                        <div className="muted">catalogue : {formatEur(Number(c.pu_catalogue_ht))}</div>
                      )}
                    </td>
                    <td className="right">
                      <input
                        className="input input--sm input--nombre"
                        inputMode="decimal"
                        aria-label={`Temps de pose par unité : ${l.designation}`}
                        placeholder="catalogue"
                        value={l.temps}
                        onChange={(e) => changer(i, 'temps', e.target.value)}
                      />
                      {c?.temps_pose_catalogue_h != null && (
                        <div className="muted">catalogue : {formatNombre(Number(c.temps_pose_catalogue_h))} h</div>
                      )}
                    </td>
                    <td>
                      <button
                        className="btn btn--ghost btn--sm"
                        aria-label={`Retirer ${l.designation}`}
                        title="Retirer la ligne"
                        onClick={() => onEdition(edition.filter((_, j) => j !== i))}
                      >
                        <Trash2 aria-hidden />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <div className="revue__edition">
          <div className="form-ligne">
            <div className="field">
              <label htmlFor="ajout-produit">Ajouter un produit du catalogue</label>
              <select id="ajout-produit" className="input" value={ajout} onChange={(e) => setAjout(e.target.value)}>
                <option value="">Choisir un produit…</option>
                {produits
                  .filter((p) => !presentes.has(p.ref))
                  .map((p) => (
                    <option key={p.ref} value={p.ref}>
                      {p.designation} ({p.ref})
                    </option>
                  ))}
              </select>
            </div>
            <button className="btn btn--secondary btn--sm" disabled={!ajout} onClick={ajouter}>
              <Plus aria-hidden /> Ajouter
            </button>
          </div>
          {erreur && <p className="texte-erreur" role="alert">{erreur}</p>}
          <p className="muted">
            Un prix ou un temps laissé vide reprend la valeur du catalogue. Le moteur recalcule les totaux et la TVA ;
            vos modifications sont gardées si vous relancez le copilote.
          </p>
          <div className="form-ligne">
            <button className="btn btn--ghost btn--sm" disabled={occupe} onClick={() => { setErreur(null); onEdition(null) }}>
              <X aria-hidden /> Annuler
            </button>
            <button className="btn btn--primary btn--sm" disabled={occupe} onClick={enregistrer}>
              {occupe ? 'Recalcul…' : 'Enregistrer et recalculer'}
            </button>
          </div>
        </div>
      </>
    )
  }

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Produit</th>
            <th className="right">Qté</th>
            <th className="right">PU HT</th>
            <th className="right">Fourniture</th>
            <th className="right">Pose</th>
            <th>TVA</th>
            <th>Tiré de la note</th>
            <th>Vérifié</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((l) => {
            const ex = extraites.find((x) => x.ref === l.ref_produit)
            const prixModifie = !egal(l.pu_vente_ht, l.pu_catalogue_ht) && l.pu_catalogue_ht != null
            const tempsModifie = !egal(l.temps_pose_unitaire_h, l.temps_pose_catalogue_h) && l.temps_pose_catalogue_h != null
            return (
              <tr key={l.ref_produit}>
                <td>
                  {l.designation}
                  <div className="muted">
                    {l.ref_produit}
                    {l.majorations.length > 0 && ` · ${l.majorations.join(', ')}`}
                  </div>
                </td>
                <td className="right num">{l.quantite}</td>
                <td className="right num">
                  {formatEur(Number(l.pu_vente_ht))}
                  {prixModifie && (
                    <div className="muted" title="Prix saisi par Bruno">
                      catalogue : {formatEur(Number(l.pu_catalogue_ht))}
                    </div>
                  )}
                </td>
                <td className="right num">{formatEur(Number(l.total_fourniture_ht))}</td>
                <td className="right num">
                  {formatEur(Number(l.total_pose_ht))}
                  <div className="muted">
                    {formatNombre(Number(l.heures_pose))} h{tempsModifie && ' (temps modifié)'}
                  </div>
                </td>
                <td>
                  {brouillon.tva_bloquee ? (
                    <Badge tone="warning">à confirmer</Badge>
                  ) : (
                    <>
                      <Tva taux={Number(l.taux_tva)} />
                      <div className="muted" title={l.explication_tva}>{l.code_regle_tva}</div>
                    </>
                  )}
                </td>
                <td className="justif">
                  {ex?.manuelle && ex.justification === JUSTIFICATION_MANUELLE ? (
                    <Badge plain>Ajoutée par Bruno</Badge>
                  ) : (
                    ex && `« ${ex.justification} »`
                  )}
                  {!ex?.manuelle && modifiees.has(l.ref_produit) && (
                    <div>
                      <Badge tone="info">Modifiée</Badge>
                    </div>
                  )}
                  {ex?.doute && <div className="muted">{ex.doute}</div>}
                </td>
                <td>
                  <label className="check">
                    <input
                      type="checkbox"
                      aria-label={`Vérifié : ${l.designation}`}
                      checked={verifies.has(l.ref_produit)}
                      onChange={() => onVerifier(l.ref_produit)}
                    />
                  </label>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** Ouvre la modification à partir des lignes chiffrées. */
export function BoutonModifier({ brouillon, onEdition, disabled }: {
  brouillon: Brouillon
  onEdition: (lignes: LigneSaisie[]) => void
  disabled: boolean
}) {
  return (
    <button
      className="btn btn--secondary btn--sm"
      disabled={disabled}
      onClick={() => onEdition(saisieDepuisLignes(brouillon.chiffrage?.lignes ?? []))}
    >
      <Pencil aria-hidden /> Modifier les lignes
    </button>
  )
}
