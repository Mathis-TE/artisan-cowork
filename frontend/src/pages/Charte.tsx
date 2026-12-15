import { Check, Plus, Trash2 } from 'lucide-react'
import { Alert, Badge, Card, Kpi, PageHeader, Source, Tva } from '../components/ui'
import { Logo } from '../components/Logo'

const familles = [
  {
    nom: 'Ardoise',
    role: "L'ardoise d'Angers : texte, navigation, structure",
    nuances: ['950', '900', '800', '700', '600', '500', '400', '300', '200'].map((n) => `--ardoise-${n}`),
  },
  {
    nom: 'Chêne',
    role: 'Le bois travaillé : couleur de marque et actions',
    nuances: ['700', '600', '500', '300', '100', '50'].map((n) => `--chene-${n}`),
  },
  {
    nom: 'Papier',
    role: 'Le devis imprimé : fonds et surfaces',
    nuances: ['0', '50', '100', '200', '300'].map((n) => `--papier-${n}`),
  },
  {
    nom: 'Sémantiques',
    role: 'États métier, toujours accompagnés d’un libellé',
    nuances: ['--sauge-600', '--ocre-600', '--brique-600', '--loire-600', '--sauge-50', '--ocre-50', '--brique-50', '--loire-50'],
  },
  {
    nom: 'Graphiques',
    role: 'Séries de données, ordre fixe, validé daltonisme',
    nuances: ['--viz-1', '--viz-2', '--viz-3'],
  },
]

const echelle = [
  { token: '--text-2xl', px: 40, usage: 'Chiffres KPI', display: true },
  { token: '--text-xl', px: 30, usage: 'Titre de page', display: true },
  { token: '--text-lg', px: 22, usage: 'Sous-titre', display: true },
  { token: '--text-md', px: 17, usage: 'Titre de carte' },
  { token: '--text-base', px: 15, usage: 'Corps de texte' },
  { token: '--text-sm', px: 13, usage: 'Tableaux, libellés' },
  { token: '--text-xs', px: 12, usage: 'Légendes, badges' },
]

export function Charte() {
  return (
    <>
      <PageHeader
        eyebrow="Charte graphique · v1"
        title="Ardoise & Chêne"
        description="Un outil d'atelier, pas un logiciel de bureau : sobre, chaleureux, lisible le soir après une journée de chantier. Chaque valeur vient de src/styles/tokens.css."
      />

      <Card title="Principes">
        <div className="grid grid--3 principles">
          <div>
            <h3>1. Traçable</h3>
            <p className="muted">Chaque chiffre affiche sa source dans une puce pointillée. Bruno ne doit jamais se demander « d'où sort ce prix ? ».</p>
          </div>
          <div>
            <h3>2. Bruno décide</h3>
            <p className="muted">Les actions irréversibles (envoi, PDF) restent verrouillées tant que la validation humaine n'est pas faite.</p>
          </div>
          <div>
            <h3>3. Calme</h3>
            <p className="muted">Fond papier, une seule couleur d'accent. La couleur vive est réservée aux statuts et aux alertes.</p>
          </div>
        </div>
      </Card>

      <Card title="Logo">
        <div className="row" style={{ gap: 'var(--space-8)' }}>
          <div className="logo-demo logo-demo--light">
            <Logo size={56} />
            <span className="brand__name" style={{ color: 'var(--color-text)' }}>
              Ateliers Michel
              <span className="brand__sub" style={{ color: 'var(--color-brand)' }}>Copilote</span>
            </span>
          </div>
          <div className="logo-demo logo-demo--dark">
            <Logo size={56} />
            <span className="brand__name" style={{ color: 'var(--papier-50)' }}>
              Ateliers Michel
              <span className="brand__sub">Copilote</span>
            </span>
          </div>
          <p className="muted" style={{ maxWidth: 360 }}>
            Une fenêtre à deux vantaux, le cœur du métier, sur un carré chêne. Zone de protection : la moitié de la largeur
            du symbole. Taille minimale : 24 px.
          </p>
        </div>
      </Card>

      <Card title="Couleurs">
        <div className="stack" style={{ gap: 'var(--space-6)' }}>
          {familles.map((f) => (
            <div key={f.nom}>
              <div className="row" style={{ marginBottom: 'var(--space-2)' }}>
                <strong>{f.nom}</strong>
                <span className="muted" style={{ fontSize: 'var(--text-sm)' }}>{f.role}</span>
              </div>
              <div className="swatches">
                {f.nuances.map((v) => (
                  <div key={v} className="swatch">
                    <span style={{ background: `var(${v})` }} />
                    <code>{v.replace('--', '')}</code>
                  </div>
                ))}
              </div>
            </div>
          ))}
          <Alert tone="info" title="Règles de contraste (WCAG AA)">
            Texte courant en ardoise-900 (13:1) ou ardoise-600 (5,3:1). Boutons et liens en chêne-600 (5,4:1 sur blanc). Le
            chêne-500 (3,9:1) est réservé aux icônes et décorations, jamais au texte.
          </Alert>
        </div>
      </Card>

      <Card title="Typographie">
        <div className="grid grid--3" style={{ marginBottom: 'var(--space-6)' }}>
          <div className="font-card">
            <span className="font-card__sample" style={{ fontFamily: 'var(--font-display)' }}>Aa</span>
            <strong>Fraunces</strong>
            <span className="muted">Titres de page et chiffres clés. Un serif à l'empattement doux, qui évoque l'artisanat.</span>
          </div>
          <div className="font-card">
            <span className="font-card__sample" style={{ fontFamily: 'var(--font-sans)' }}>Aa</span>
            <strong>Inter Tight</strong>
            <span className="muted">Toute l'interface. Compacte et lisible dans les tableaux denses, chiffres tabulaires.</span>
          </div>
          <div className="font-card">
            <span className="font-card__sample" style={{ fontFamily: 'var(--font-mono)' }}>Aa</span>
            <strong>IBM Plex Mono</strong>
            <span className="muted">Codes de règles, références produits, n° de devis et de factures.</span>
          </div>
        </div>
        <div className="type-scale">
          {echelle.map((e) => (
            <div key={e.token} className="type-scale__row">
              <code>{e.token}</code>
              <span className="muted num">{e.px} px</span>
              <span style={{ fontSize: `var(${e.token})`, fontFamily: e.display ? 'var(--font-display)' : undefined, fontWeight: e.display ? 600 : undefined }}>
                {e.usage}
              </span>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid--1-1">
        <Card title="Boutons">
          <div className="stack">
            <div className="row">
              <button className="btn btn--primary">
                <Check aria-hidden /> Valider
              </button>
              <button className="btn btn--secondary">
                <Plus aria-hidden /> Secondaire
              </button>
              <button className="btn btn--ghost">Discret</button>
              <button className="btn btn--danger">
                <Trash2 aria-hidden /> Supprimer
              </button>
            </div>
            <div className="row">
              <button className="btn btn--primary" disabled>
                Verrouillé
              </button>
              <button className="btn btn--secondary btn--sm">Petit</button>
            </div>
            <p className="muted" style={{ fontSize: 'var(--text-sm)' }}>
              Un seul bouton primaire par zone. Le primaire désactivé matérialise le garde-fou « validation Bruno ».
            </p>
          </div>
        </Card>

        <Card title="Statuts & étiquettes">
          <div className="stack">
            <div className="row">
              <Badge>Brouillon</Badge>
              <Badge tone="info">Envoyé</Badge>
              <Badge tone="brand">En attente</Badge>
              <Badge tone="warning">Relancé 2×</Badge>
              <Badge tone="success">Signé</Badge>
              <Badge tone="danger">Perdu</Badge>
            </div>
            <div className="row">
              <Tva taux={5.5} />
              <Tva taux={10} />
              <Tva taux={20} />
              <span className="muted" style={{ fontSize: 'var(--text-sm)' }}>Taux de TVA : code couleur constant</span>
            </div>
            <div className="row">
              <Source rule>RGE-FEN-01</Source>
              <Source rule>MAJ-CHNT-ACCES-08</Source>
              <Source>KL-BAIE-ALU-02</Source>
              <Source>scan_DOC_20260156.jpg</Source>
            </div>
            <p className="muted" style={{ fontSize: 'var(--text-sm)' }}>
              Puce de source, l'élément signature : bordure pointillée, police mono. Chêne pour une règle métier, neutre pour
              un fichier ou une référence.
            </p>
          </div>
        </Card>
      </div>

      <div className="grid grid--1-1">
        <Card title="Alertes">
          <div className="stack">
            <Alert tone="danger" title="Critique : bloque l'envoi">TVA 5,5 % sans attestation, accord expiré.</Alert>
            <Alert tone="warning" title="À traiter">Échéance J-30, avoir attendu, information manquante.</Alert>
            <Alert tone="info" title="Information">Contexte utile, sans action requise.</Alert>
            <Alert tone="success" title="Succès">Validation enregistrée.</Alert>
          </div>
        </Card>

        <div className="stack">
          <Kpi label="Indicateur clé" value="54" unit="%" foot="Chiffre en Fraunces, libellé en Inter Tight" />
          <Card title="Espacements & formes">
            <div className="spacing">
              {[1, 2, 3, 4, 6, 8, 12].map((s) => (
                <div key={s} className="spacing__row">
                  <code>space-{s}</code>
                  <span style={{ width: `var(--space-${s})` }} />
                  <span className="muted num">{s * 4} px</span>
                </div>
              ))}
            </div>
            <hr className="divider" />
            <div className="row" style={{ gap: 'var(--space-4)' }}>
              {['sm', 'md', 'lg'].map((r) => (
                <div key={r} className="radius-demo" style={{ borderRadius: `var(--radius-${r})` }}>
                  radius-{r}
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </>
  )
}
