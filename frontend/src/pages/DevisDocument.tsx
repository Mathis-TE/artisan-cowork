/**
 * Document de devis imprimable (route /devis/:numero), hors du menu de l'application. Les mentions légales
 * (SIRET, RCS, TVA intracommunautaire, assureur…) viennent des variables VITE_* du build, avec une valeur par défaut.
 */
import { Fragment, useEffect, type ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Blinds, Columns2, DoorClosed, Library, Printer } from 'lucide-react'
import { api, type DevisDetail, type LigneDevis } from '../api/client'
import { useApi } from '../api/useApi'
import { Alert, Card, EtatChargement } from '../components/ui'
import { statutDevis } from '../lib/labels'
import { formatDate, formatEur, formatNombre } from '../lib/format'

/**
 * Document client d'un devis enregistré, mis en page comme les devis papier
 * des Ateliers Michel (A4, 3 pages). « Imprimer » produit le PDF via le navigateur.
 */

const envConfig = (cle: string, defaut: string): string => {
  const valeur = (import.meta.env as Record<string, string | undefined>)[cle]
  return valeur && valeur.trim() ? valeur.trim() : defaut
}

const ENTREPRISE = {
  nom: 'Les Ateliers Michel',
  accroche: 'Menuiserie depuis 1966',
  siege: "ZI La Sablonnière, 49220 Le Lion d'Angers",
  agence: '30 bd Carnot, 49100 Angers',
  tel: '02 41 18 08 63',
  email: 'contact@lesateliersmichel.fr',
  site: 'www.lesateliersmichel.fr',
  contact: 'Bruno Lemétayer',
  formeJuridique: envConfig('VITE_FORME_JURIDIQUE', 'SARL'),
  capital: envConfig('VITE_CAPITAL', 'non renseigné'),
  siret: envConfig('VITE_SIRET', 'en cours de mise à jour'),
  rcs: envConfig('VITE_RCS', 'Angers'),
  tvaIntra: envConfig('VITE_TVA_INTRA', 'non renseignée'),
  assureur: envConfig('VITE_ASSUREUR', 'Assureur décennal (voir attestation)'),
  policeDecennale: envConfig('VITE_POLICE_DECENNALE', 'disponible sur demande'),
  numRge: envConfig('VITE_NUM_RGE', 'Qualibat RGE actif'),
  mediateur: envConfig('VITE_MEDIATEUR', 'CM2C — 49 rue de Ponthieu, 75008 Paris (www.cm2c.net)'),
}

const MENTIONS_LEGALES =
  `${ENTREPRISE.nom} · Siège : ${ENTREPRISE.siege} · ${ENTREPRISE.tel} · ${ENTREPRISE.formeJuridique} · ` +
  `capital ${ENTREPRISE.capital} · SIRET ${ENTREPRISE.siret} · RCS ${ENTREPRISE.rcs} · TVA ${ENTREPRISE.tvaIntra} · ` +
  `Assurance décennale : ${ENTREPRISE.assureur}, police ${ENTREPRISE.policeDecennale}, couverture France métropolitaine`

const VALIDITE_JOURS = 30
const ACOMPTE_PCT = 30

const LIBELLE_MAJORATION: Record<string, string> = {
  'MAJ-CHNT-ACCES-08': 'Majoration accès difficile',
  'MAJ-CHNT-DEPOSE-07': 'Majoration dépose totale du dormant',
  'MAJ-CHNT-CENTRE-09': 'Majoration contraintes centre-ville',
}

const NB_PAGES = 3

function ajouterJours(iso: string, jours: number) {
  const d = new Date(iso)
  d.setDate(d.getDate() + jours)
  return d.toISOString().slice(0, 10)
}

function IconeProduit({ categorie }: { categorie: string }) {
  const c = categorie.toLowerCase()
  const Icon = c.includes('volet') ? Blinds : c.includes('porte') ? DoorClosed : c.includes('agencement') ? Library : Columns2
  return (
    <span className="doc-table__icon">
      <Icon aria-hidden />
    </span>
  )
}

function caracteristiques(l: LigneDevis) {
  const parts = [`${l.dimensions} cm`]
  if (l.uw !== null) {
    parts.push(
      l.categorie.toLowerCase().includes('volet')
        ? `ΔR ${formatNombre(l.uw)} m².K/W`
        : `${l.categorie.toLowerCase().includes('porte d') ? 'Ud' : 'Uw'} ${formatNombre(l.uw)} W/m².K`,
    )
  }
  parts.push(`Réf. ${l.ref}`)
  return parts.join(' · ')
}

const tva = (t: number) => `${formatNombre(t)} %`

function Ligne({ titre, sous, unite, qte, pu, total, taux, icone }: {
  titre: ReactNode
  sous?: ReactNode
  unite: string
  qte: number
  pu: number
  total: number
  taux: number
  icone?: ReactNode
}) {
  return (
    <tr>
      <td>
        <div className="doc-table__designation">
          {icone}
          <div>
            <strong>{titre}</strong>
            {sous && <small>{sous}</small>}
          </div>
        </div>
      </td>
      <td>{unite}</td>
      <td className="center">{formatNombre(qte)}</td>
      <td className="right">{formatEur(pu)}</td>
      <td className="right"><strong>{formatEur(total)}</strong></td>
      <td className="right">{tva(taux)}</td>
    </tr>
  )
}

function Page({ d, numero, titre, children }: { d: DevisDetail; numero: number; titre?: string; children: ReactNode }) {
  return (
    <section className="doc-page">
      {titre && (
        <header className="doc-page__head">
          <h2>
            DEVIS N° {d.numero} — {titre}
          </h2>
          <span>
            {d.client} · {formatDate(d.date)}
          </span>
        </header>
      )}
      <div className="doc-page__body">{children}</div>
      <footer className="doc-page__foot">
        <span>{MENTIONS_LEGALES}</span>
        <strong>
          Page {numero}/{NB_PAGES}
        </strong>
      </footer>
    </section>
  )
}

function Document({ d }: { d: DevisDetail }) {
  const tauxHoraires = [...new Set(d.lignes.map((l) => l.tauxHoraire))]
  const tauxUnique = tauxHoraires.length === 1 ? tauxHoraires[0] : null
  const tauxDistincts = [...new Set(d.lignes.map((l) => l.tva))].sort((a, b) => a - b)
  const tauxAffiches = tauxDistincts.length > 0 ? tauxDistincts : [20]
  const autresTaux = [5.5, 10, 20].filter((t) => !tauxAffiches.includes(t))

  const avec55 = d.tva.some((t) => t.taux === 5.5)
  const avec10 = d.tva.some((t) => t.taux === 10)
  const avecTvaReduite = d.tva.some((t) => t.taux < 20)
  const libellesTauxReduits = [avec55 && '5,5 %', avec10 && '10 %'].filter(Boolean).join(' et ')

  const totalTva = d.tva.reduce((s, t) => s + t.montant, 0)
  const acompte = Math.round(d.totalTtc * ACOMPTE_PCT) / 100
  const majorations = d.lignes.filter((l) => l.majoration)
  const nature = d.objet || d.lignes.map((l) => `${l.quantite} × ${l.designation.toLowerCase()}`).join(', ')

  return (
    <article className="doc" aria-label={`Devis ${d.numero}`}>
      {/* ---------------- Page 1 : en-tête, client, détail ---------------- */}
      <Page d={d} numero={1}>
        <header className="doc-head">
          <div className="doc-head__brand">
            <span className="doc-logo" aria-hidden>
              <span className="doc-logo__mark" />
              <span className="doc-logo__text">
                <small>LES</small>
                ATELIERS
                <em>MICHEL</em>
              </span>
            </span>
            <p>
              <strong>{ENTREPRISE.nom}</strong> — {ENTREPRISE.accroche}
              <br />
              Siège : {ENTREPRISE.siege} · Agence : {ENTREPRISE.agence}
              <br />
              {ENTREPRISE.tel} · {ENTREPRISE.email} · {ENTREPRISE.site}
            </p>
          </div>
          <div className="doc-head__labels">
            <div>
              <span className="doc-tag">RGE</span>
              <span className="doc-tag">RÉSEAU SOLABAIE</span>
            </div>
            <span>Entreprise certifiée RGE — {ENTREPRISE.numRge}</span>
            <span>
              Devis <strong className="doc-accent">gratuit</strong>
            </span>
          </div>
        </header>

        <div className="doc-title">
          <h1>DEVIS N° {d.numero}</h1>
          <span>
            Établi le <strong>{formatDate(d.date)}</strong> · Valable jusqu'au{' '}
            <strong>{formatDate(ajouterJours(d.date, VALIDITE_JOURS))}</strong>
          </span>
        </div>

        <div className="doc-infos">
          <dl>
            <dt>Votre contact</dt>
            <dd>
              {ENTREPRISE.contact} — {ENTREPRISE.tel}
            </dd>
            <dt>Lieu d'exécution</dt>
            <dd>{d.ville || 'Adresse à confirmer'}</dd>
            {avecTvaReduite && (
              <>
                <dt>Logement</dt>
                <dd>
                  Habitation achevée depuis plus de 2 ans
                  {avec55 && avec10
                    ? ' (TVA 5,5 % RGE et 10 % rénovation)'
                    : avec55
                      ? ' (rénovation énergétique RGE)'
                      : ' (rénovation standard)'}
                </dd>
              </>
            )}
            <dt>Temps de pose estimé</dt>
            <dd>{formatNombre(Math.round(d.heures * 10) / 10)} h</dd>
            <dt>Statut</dt>
            <dd>{d.valide ? 'Validé par le chiffreur' : 'Brouillon — non validé'}</dd>
          </dl>
          <aside className="doc-client">
            <span className="doc-label">Client</span>
            <strong>{d.client}</strong>
            <span>{d.ville || 'Adresse à compléter'}</span>
          </aside>
        </div>

        <p className="doc-nature">
          <strong className="doc-accent">Nature des travaux :</strong> {nature}.
        </p>

        <table className="doc-table">
          <thead>
            <tr>
              <th>Désignation</th>
              <th>Unité</th>
              <th className="center">Qté</th>
              <th className="right">PU HT</th>
              <th className="right">Total HT</th>
              <th className="right">TVA</th>
            </tr>
          </thead>
          <tbody>
            <tr className="doc-table__section">
              <td colSpan={6}>1 · FOURNITURES</td>
            </tr>
            {d.lignes.map((l, idx) => (
              <Ligne
                key={`f-${l.ref}-${idx}`}
                icone={<IconeProduit categorie={l.categorie} />}
                titre={l.designation}
                sous={caracteristiques(l)}
                unite="u"
                qte={l.quantite}
                pu={l.puVenteHt}
                total={l.totalFournitureHt}
                taux={l.tva}
              />
            ))}
            <tr className="doc-table__section">
              <td colSpan={6}>
                2 · MAIN-D'ŒUVRE{tauxUnique !== null && ` — TAUX HORAIRE ${formatEur(tauxUnique)} HT`}
              </td>
            </tr>
            {d.lignes.map((l, idx) => (
              <Ligne
                key={`p-${l.ref}-${idx}`}
                titre={`Pose — ${l.designation}${l.quantite > 1 ? ` (× ${l.quantite})` : ''}`}
                sous="Pose selon DTU 36.5, calfeutrement et réglages"
                unite="h"
                qte={Math.round(l.heuresBase * 100) / 100}
                pu={l.tauxHoraire}
                total={l.poseBaseHt}
                taux={l.tva}
              />
            ))}
            {majorations.map((l, idx) => (
              <Ligne
                key={`m-${l.ref}-${idx}`}
                titre={l.majoration!.codes.map((c) => LIBELLE_MAJORATION[c] ?? c).join(' + ')}
                sous={`+${formatNombre(l.majoration!.pct)} % du temps de pose — ${l.designation}`}
                unite="h"
                qte={Math.round(l.majoration!.heures * 100) / 100}
                pu={l.tauxHoraire}
                total={l.majoration!.montantHt}
                taux={l.tva}
              />
            ))}
          </tbody>
        </table>
      </Page>

      {/* ---------------- Page 2 : récapitulatif et conditions ---------------- */}
      <Page d={d} numero={2} titre="Récapitulatif et conditions">
        {tauxUnique !== null && (
          <p>
            <strong>Taux horaire de main-d'œuvre :</strong> {formatEur(tauxUnique)} HT, soit{' '}
            {tauxAffiches.map((t, idx) => (
              <Fragment key={t}>
                {idx > 0 && ' · '}
                <strong>{formatEur(tauxUnique * (1 + t / 100))} TTC</strong> (TVA {tva(t)})
              </Fragment>
            ))}
            {autresTaux.length > 0 &&
              autresTaux.map((t) => ` — ${formatEur(tauxUnique * (1 + t / 100))} TTC à ${tva(t)}`).join('')}
            .
          </p>
        )}
        <p>
          <strong>Décompte du temps :</strong> temps estimé forfaitairement à {formatNombre(Math.round(d.heures * 10) / 10)} h.
          Le prix est ferme : aucun temps supplémentaire ne sera facturé sans avenant signé par le client.
        </p>

        <div className="doc-recap">
          <div className="doc-box doc-box--muted">
            <span className="doc-label">Conditions de règlement</span>
            <p>
              Acompte de <strong>{ACOMPTE_PCT} %</strong> à la commande, soit <strong>{formatEur(acompte)} TTC</strong>,
              solde à réception des travaux.
            </p>
            <p>
              Paiement : virement ou chèque. Aucun paiement ne peut être demandé avant 7 jours si le contrat est signé hors
              établissement.
            </p>
            <p className="doc-muted">Pénalités de retard : 3 fois le taux d'intérêt légal. Pas d'escompte pour paiement anticipé.</p>
          </div>

          <dl className="doc-totaux">
            <dt>Total fournitures HT</dt>
            <dd>{formatEur(d.fournitureHt)}</dd>
            <dt>Total main-d'œuvre HT</dt>
            <dd>{formatEur(d.poseHt)}</dd>
            <dt className="doc-totaux__strong">Total HT</dt>
            <dd className="doc-totaux__strong">{formatEur(d.totalHt)}</dd>
            {d.tva.map((t) => (
              <Fragment key={t.taux}>
                <dt>
                  TVA {tva(t.taux)} <small>(sur {formatEur(t.base)})</small>
                </dt>
                <dd>{formatEur(t.montant)}</dd>
              </Fragment>
            ))}
            {d.tva.length > 1 && (
              <>
                <dt>Total TVA</dt>
                <dd>{formatEur(totalTva)}</dd>
              </>
            )}
            <dt className="doc-totaux__ttc">TOTAL TTC</dt>
            <dd className="doc-totaux__ttc">{formatEur(d.totalTtc)}</dd>
          </dl>
        </div>

        <div className="doc-box doc-box--accent">
          <span className="doc-label">Raccordements non compris — périmètre de notre intervention</span>
          <p>
            {ENTREPRISE.nom} fournissent et posent <strong>uniquement les menuiseries qu'ils fabriquent ou commercialisent</strong>{' '}
            (fenêtres, portes, volets, habillages). Aucun raccordement de plomberie, de chauffage, d'électricité, d'alarme, de
            domotique ou de réseau n'est réalisé par notre entreprise ; ces travaux relèvent d'un professionnel qualifié choisi
            par le client.
          </p>
        </div>

        <div className="doc-cols">
          <div className="doc-box">
            <span className="doc-label">Compris dans le prix</span>
            <ul>
              <li>Fourniture et pose des menuiseries listées en page 1</li>
              <li>Calfeutrement, réglages et nettoyage de fin de chantier</li>
              <li>Protection des sols et du mobilier sur la zone de travail</li>
            </ul>
          </div>
          <div className="doc-box">
            <span className="doc-label">Non compris</span>
            <ul>
              <li>Raccordements électriques, plomberie et autres réseaux</li>
              <li>Travaux de peinture, plâtrerie ou reprise de maçonnerie</li>
              <li>Démarches administratives (déclaration préalable, copropriété)</li>
              <li>Toute prestation non décrite dans ce devis (avenant obligatoire)</li>
            </ul>
          </div>
        </div>

        <section className="doc-infos-comp">
          <span className="doc-label">Informations complémentaires</span>
          <p>
            <strong>Cotes :</strong> les dimensions seront confirmées par un métré définitif avant fabrication.
          </p>
          {avec55 && (
            <p>
              <strong>TVA à 5,5 % :</strong> menuiseries performantes posées par une entreprise RGE dans un logement de plus de
              2 ans (art. 278-0 bis A du CGI). Attestation à signer en page 3.
            </p>
          )}
          {avec10 && (
            <p>
              <strong>TVA à 10 % :</strong> travaux d'amélioration, de transformation, d'aménagement et d'entretien dans un
              logement achevé depuis plus de 2 ans (art. 279-0 bis du CGI). Attestation à signer en page 3.
            </p>
          )}
          {d.mentions.map((m) => (
            <p key={m}>
              <strong>Mention :</strong> {m}
            </p>
          ))}
          <p>
            <strong>Garanties :</strong> garantie de parfait achèvement (1 an), garantie biennale de bon fonctionnement (2 ans),
            garantie décennale (10 ans) — {ENTREPRISE.assureur}, police {ENTREPRISE.policeDecennale}, couverture France métropolitaine.
          </p>
          <p>
            <strong>Médiation :</strong> en cas de litige, le client peut recourir gratuitement au médiateur de la consommation :{' '}
            {ENTREPRISE.mediateur}.
          </p>
        </section>
      </Page>

      {/* ---------------- Page 3 : acceptation ---------------- */}
      <Page d={d} numero={3} titre="Acceptation">
        <div className="doc-box">
          <span className="doc-label">Conservation des pièces remplacées</span>
          <p>
            Souhaitez-vous conserver les pièces, éléments ou appareils remplacés ? <span className="doc-check" /> OUI{' '}
            <span className="doc-check" /> NON
          </p>
          <p className="doc-muted">Signature du consommateur précédée de la mention manuscrite « Lu et approuvé »</p>
          <div className="doc-sign" />
          <p className="doc-muted">Modèle-type de l'annexe 2 de l'arrêté du 24 janvier 2017.</p>
        </div>

        {avecTvaReduite && (
          <div className="doc-box">
            <span className="doc-label">
              Attestation pour l'application du taux réduit de TVA ({libellesTauxReduits})
            </span>
            <p>
              Je soussigné(e) <span className="doc-blank" />, certifie, en qualité de preneur de la prestation, que les travaux
              réalisés portent sur des locaux à usage d'habitation achevés depuis plus de deux ans, qu'ils ont la nature de{' '}
              {avec55 && avec10
                ? "travaux de rénovation énergétique (TVA 5,5 %, art. 278-0 bis A du CGI) et de travaux d'amélioration, d'aménagement ou d'entretien (TVA 10 %, art. 279-0 bis du CGI)"
                : avec55
                  ? 'travaux de rénovation énergétique éligibles au taux de 5,5 % (art. 278-0 bis A du CGI)'
                  : "travaux d'amélioration, de transformation, d'aménagement ou d'entretien éligibles au taux de 10 % (art. 279-0 bis du CGI)"}
              , et que, sur une période de deux ans au plus, ils n'ont ni concouru à la production d'un immeuble neuf, ni conduit
              à augmenter la surface de plancher des locaux existants de plus de 10 %. Document à conserver en double exemplaire
              pendant 5 ans.
            </p>
          </div>
        )}

        <div className="doc-accord">
          <h3>BON POUR ACCORD</h3>
          <div className="doc-cols">
            <div>
              <p>Devis reçu avant l'exécution des travaux. Mention manuscrite « Bon pour accord » :</p>
              <div className="doc-sign" />
            </div>
            <div>
              <p>
                Fait à <span className="doc-blank" />, le ……/……/……
              </p>
              <p className="doc-muted">Signature du client</p>
              <div className="doc-sign" />
            </div>
          </div>
        </div>

        <div className="doc-retractation">
          <p>
            <strong>Droit de rétractation :</strong> si le contrat est conclu hors établissement (à domicile), le client dispose
            de 14 jours à compter de sa signature pour se rétracter, sans motif ni pénalité (art. L221-18 du Code de la
            consommation), en renvoyant le formulaire ci-dessous par courrier ou par e-mail.
          </p>
          <p>
            <strong>Formulaire de rétractation</strong> — À l'attention de {ENTREPRISE.nom}, {ENTREPRISE.siege}, {ENTREPRISE.email} :
            je vous notifie par la présente ma rétractation du contrat portant sur la prestation de services ci-dessus. Commandé
            le : <span className="doc-blank" /> · Nom du client : <span className="doc-blank" /> · Adresse :{' '}
            <span className="doc-blank" /> · Date et signature : <span className="doc-blank" />
          </p>
        </div>
      </Page>
    </article>
  )
}

/** Devis importé du tableur de suivi : seuls le montant et le suivi sont connus, pas le détail des lignes. */
function Historique({ d }: { d: DevisDetail }) {
  return (
    <div style={{ maxWidth: 720, margin: 'var(--space-6) auto' }}>
      <Card title={`Devis ${d.numero} · ${d.client}`}>
        <Alert tone="info" title="Devis repris de l’ancien tableur de suivi">
          Le montant et le suivi sont connus ; le détail des lignes n’existait pas dans le tableur.
        </Alert>
        <dl className="kv">
          <dt>Date</dt><dd>{formatDate(d.date)}</dd>
          <dt>Ville</dt><dd>{d.ville || '—'}</dd>
          <dt>Objet</dt><dd>{d.objet || '—'}</dd>
          <dt>Total HT</dt><dd>{formatEur(d.totalHt)}</dd>
          <dt>Total TTC</dt><dd>{formatEur(d.totalTtc)}</dd>
          <dt>Statut</dt><dd>{statutDevis[d.statut].label}{d.relances ? ` · ${d.relances} relance(s)` : ''}</dd>
          <dt>Remarque</dt><dd>{d.remarque || '—'}</dd>
        </dl>
      </Card>
    </div>
  )
}

/** Devis prêt à imprimer ou à enregistrer en PDF depuis le navigateur. */
export function DevisDocument() {
  const { numero = '' } = useParams()
  const { data, erreur, chargement, recharger } = useApi(() => api.devisDetail(numero), [numero])
  const [params] = useSearchParams()
  const imprimer = params.get('imprimer') === '1'
  // Arrivée depuis « Valider et générer le PDF » : on ouvre directement l'impression (Enregistrer en PDF).
  useEffect(() => {
    if (imprimer && data) {
      const t = window.setTimeout(() => window.print(), 300)
      return () => window.clearTimeout(t)
    }
  }, [imprimer, data])

  return (
    <div className="doc-viewer">
      <nav className="doc-toolbar" aria-label="Actions du document">
        <Link to="/" className="btn btn--ghost btn--sm">
          <ArrowLeft aria-hidden /> Tableau de bord
        </Link>
        <span className="doc-toolbar__title">{data ? `Devis ${data.numero} · ${data.client}` : `Devis ${numero}`}</span>
        <button className="btn btn--primary btn--sm" disabled={!data} onClick={() => window.print()}>
          <Printer aria-hidden /> Imprimer / PDF
        </button>
      </nav>
      <EtatChargement chargement={chargement && !data} erreur={erreur} recharger={recharger} />
      {data && (data.historique && data.lignes.length === 0 ? <Historique d={data} /> : <Document d={data} />)}
    </div>
  )
}
