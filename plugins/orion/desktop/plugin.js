// orion, la page : la vue de l'Empire dans le Desktop de Hermes.
// Un seul module ESM, sans construction. La page ne lit que GET /instantane (ctx.rest),
// mesure son volet par ResizeObserver, et n'emploie que les variables --ui-* du thème.
import { ROUTES_AREA, SIDEBAR_NAV_AREA, useQuery } from '@hermes/plugin-sdk'
import { createElement as h, useEffect, useRef, useState } from 'react'

const DEFAUTS = { largeur_min: 300, colonnes_max: 4, perimee_apres_s: 900, rafraichir_s: 60 }
const MARGE = 16
const GOUTTIERE = 16
const RANG = { ok: 0, perimee: 1, coupee: 2 }
const SEPARATEUR = ' '

const WIDGETS = [
  { id: 'effet', titre: "L'effet" },
  { id: 'attente', titre: 'Ce qui attend' },
  { id: 'quetes', titre: 'Quêtes, campagnes, projets' },
  { id: 'cartes', titre: 'Cartes et portes' },
  { id: 'travail', titre: 'Le travail des agents' },
  { id: 'pulse', titre: 'Pulse' },
  { id: 'armurerie', titre: 'Armurerie' },
  { id: 'personnel', titre: 'Prive' }
]

const TEXTE_LONG = { overflowWrap: 'anywhere' }
const LISTE = { listStyle: 'none', margin: 0, padding: 0, display: 'grid', gap: 8 }
const LIGNE = { display: 'flex', flexWrap: 'wrap', gap: '4px 12px' }
const DISCRET = { color: 'var(--ui-text-tertiary)' }

// Les lectures sûres.

function objet(x) {
  return x && typeof x === 'object' && !Array.isArray(x) ? x : {}
}

function liste(x) {
  return Array.isArray(x) ? x : []
}

function reglages(page) {
  const p = objet(page)
  const lire = (cle) => {
    const v = p[cle]
    return typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : DEFAUTS[cle]
  }
  const colonnes = Math.floor(lire('colonnes_max'))
  return {
    largeur_min: lire('largeur_min'),
    colonnes_max: colonnes >= 1 ? colonnes : DEFAUTS.colonnes_max,
    perimee_apres_s: lire('perimee_apres_s'),
    rafraichir_s: lire('rafraichir_s')
  }
}

function instantaneValide(d) {
  return d && typeof d === 'object' && !Array.isArray(d) && d.sections && typeof d.sections === 'object'
}

// La grille : colonnes selon la largeur du volet, jamais selon la fenêtre.

function colonnesPour(largeur, min, max) {
  for (let n = max; n >= 2; n--) {
    if ((largeur - 2 * MARGE - (n - 1) * GOUTTIERE) / n >= min) return n
  }
  return 1
}

function placer(colonnes) {
  const places = [{ id: WIDGETS[0].id, colonne: 0, span: colonnes, rangee: 0 }]
  const reste = WIDGETS.slice(1)
  for (let debut = 0, rangee = 1; debut < reste.length; debut += colonnes, rangee++) {
    const groupe = reste.slice(debut, debut + colonnes)
    const base = Math.floor(colonnes / groupe.length)
    const extra = colonnes % groupe.length
    let colonne = 0
    groupe.forEach((w, i) => {
      const span = base + (i < extra ? 1 : 0)
      places.push({ id: w.id, colonne, span, rangee })
      colonne += span
    })
  }
  return places
}

// La fraîcheur : le pire statut des sources, et l'âge de la plus vieille.

function ageDe(src, maintenant) {
  const t = src && src.lu_a ? Date.parse(src.lu_a) : NaN
  return Number.isNaN(t) ? null : Math.max(0, Math.floor((maintenant - t) / 1000))
}

function texteAge(s) {
  if (s < 60) return "à l'instant"
  if (s < 3600) return Math.floor(s / 60) + ' min'
  if (s < 86400) return Math.floor(s / 3600) + ' h'
  return Math.floor(s / 86400) + ' j'
}

const LIBELLES = { ok: 'à jour', perimee: 'périmée', coupee: 'coupée' }

function fraicheurDe(instantane, id, perimeeApres, maintenant) {
  if (!instantane) return { statut: 'coupee', age: null, donnees: null }
  const section = objet(objet(instantane.sections)[id])
  const sources = liste(section.sources).map((k) => objet(instantane.sources)[k])
  if (sources.length === 0 || sources.some((s) => !s || !(s.statut in RANG))) {
    return { statut: 'coupee', age: null, donnees: null }
  }
  let statut = sources.reduce((pire, s) => (RANG[s.statut] > RANG[pire] ? s.statut : pire), 'ok')
  const ages = sources.map((s) => ageDe(s, maintenant))
  const age = ages.every((a) => a !== null) ? Math.max(...ages) : null
  if (statut === 'ok' && age !== null && age > perimeeApres) statut = 'perimee'
  const donnees = statut === 'coupee' ? null : section.donnees && typeof section.donnees === 'object' ? section.donnees : null
  return { statut: donnees ? statut : 'coupee', age, donnees }
}

// Les chiffres : un entier tel quel, un coût à deux décimales.

function formater(valeur, usd) {
  if (usd || !Number.isInteger(valeur)) return valeur.toFixed(2).replace('.', ',')
  return String(valeur).replace(/\B(?=(\d{3})+(?!\d))/g, SEPARATEUR)
}

function Chiffre({ chemin, valeur, unite }) {
  if (typeof valeur !== 'number' || !Number.isFinite(valeur)) {
    return h('small', null, 'n/d')
  }
  const usd = chemin.endsWith('_usd')
  return h('strong', { 'data-chiffre': chemin }, formater(valeur, usd) + (unite || usd ? ' ' + (unite || '$') : ''))
}

function Mesure({ etiquette, chemin, valeur, unite }) {
  return h(
    'div',
    { style: { display: 'grid' } },
    h('small', null, etiquette),
    h(Chiffre, { chemin, valeur, unite })
  )
}

function Rangee({ children }) {
  return h('div', { style: { display: 'flex', flexWrap: 'wrap', gap: '8px 16px' } }, children)
}

// Le burn-up en svg, à la taille de son widget.

function BurnUp({ points }) {
  const pts = liste(points).filter((p) => p && typeof p.verifies === 'number' && typeof p.prevus === 'number')
  if (pts.length === 0) return h('div', { style: DISCRET }, 'Aucun point de burn-up.')
  const L = 320
  const H = 100
  const max = Math.max(1, ...pts.map((p) => Math.max(p.verifies, p.prevus)))
  const x = (i) => (pts.length === 1 ? L / 2 : 4 + (i * (L - 8)) / (pts.length - 1))
  const y = (v) => H - 4 - (v * (H - 8)) / max
  const ligne = (cle) => pts.map((p, i) => x(i).toFixed(1) + ',' + y(p[cle]).toFixed(1)).join(' ')
  return h(
    'svg',
    {
      role: 'img',
      'aria-label': 'Burn-up : éléments vérifiés et prévus par jour',
      viewBox: '0 0 ' + L + ' ' + H,
      width: '100%',
      preserveAspectRatio: 'xMidYMid meet',
      style: { display: 'block', width: '100%', height: 'auto', maxWidth: '100%' }
    },
    h('line', { x1: 0, y1: H - 4, x2: L, y2: H - 4, stroke: 'var(--ui-stroke-secondary)', strokeWidth: 1 }),
    h('polyline', {
      points: ligne('prevus'),
      fill: 'none',
      stroke: 'var(--ui-text-quaternary)',
      strokeWidth: 2,
      strokeDasharray: '4 3'
    }),
    h('polyline', { points: ligne('verifies'), fill: 'none', stroke: 'var(--ui-accent)', strokeWidth: 2 })
  )
}

// Les huit corps de widget.

function Titre({ children }) {
  return h('span', null, children)
}

function CorpsEffet({ d }) {
  return h(
    'div',
    { style: { display: 'grid', gap: 12 } },
    h(
      Rangee,
      null,
      h(Mesure, { etiquette: 'Parcours vérifiés', chemin: 'effet.parcours_verifies', valeur: d.parcours_verifies }),
      h(Mesure, { etiquette: 'Verdicts', chemin: 'effet.verdicts', valeur: d.verdicts }),
      h(Mesure, { etiquette: 'Éléments vérifiés', chemin: 'effet.elements_verifies', valeur: d.elements_verifies }),
      h(Mesure, { etiquette: 'Coût par élément', chemin: 'effet.cout_par_element_usd', valeur: d.cout_par_element_usd })
    ),
    h(BurnUp, { points: d.burnup })
  )
}

function CorpsAttente({ d, principal }) {
  const elements = liste(d.elements)
  return h(
    'div',
    { style: { display: 'grid', gap: 8 } },
    h('div', { style: TEXTE_LONG }, principal ? 'En attente de ' + principal : 'En attente'),
    h(Mesure, { etiquette: 'Total', chemin: 'attente.total', valeur: d.total }),
    h(
      'ul',
      { style: LISTE },
      elements.map((e, i) => {
        const el = objet(e)
        return h(
          'li',
          { key: String(el.id ?? i), style: LIGNE },
          h(Titre, null, String(el.titre ?? '')),
          h('small', null, String(el.nature ?? '')),
          el.limite ? h('small', null, 'limite ' + String(el.limite)) : null
        )
      })
    )
  )
}

function CorpsQuetes({ d }) {
  return h(
    'ul',
    { style: LISTE },
    liste(d.elements).map((e, i) => {
      const el = objet(e)
      const base = 'quetes.elements.' + i + '.'
      return h(
        'li',
        { key: String(el.id ?? i), style: { display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0 } },
        h('div', { style: LIGNE }, h(Titre, null, String(el.titre ?? '')), h('small', null, String(el.nature ?? ''))),
        h(
          Rangee,
          null,
          h(Mesure, { etiquette: 'Ouvertes', chemin: base + 'cartes_ouvertes', valeur: el.cartes_ouvertes }),
          h(Mesure, { etiquette: 'Finies', chemin: base + 'cartes_finies', valeur: el.cartes_finies })
        )
      )
    })
  )
}

function CorpsCartes({ d }) {
  return h(
    'div',
    { style: { display: 'grid', gap: 8 } },
    h(Mesure, { etiquette: 'Total', chemin: 'cartes.total', valeur: d.total }),
    h(
      'ul',
      { style: LISTE },
      liste(d.elements).map((e, i) => {
        const el = objet(e)
        const porte = el.porte && typeof el.porte === 'object' ? el.porte : null
        return h(
          'li',
          { key: String(el.id ?? i), style: { display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 } },
          h('div', { style: LIGNE }, h(Titre, null, String(el.titre ?? '')), h('small', null, String(el.statut ?? ''))),
          porte
            ? h(
                'div',
                { style: DISCRET },
                'Porte ',
                h('strong', null, String(porte.nom ?? '')),
                ' : il manque ',
                String(porte.manque ?? '')
              )
            : null
        )
      })
    )
  )
}

function CorpsTravail({ d }) {
  const total = objet(d.total)
  return h(
    'div',
    { style: { display: 'grid', gap: 10 } },
    h(
      Rangee,
      null,
      h(Mesure, { etiquette: 'Tokens en entrée', chemin: 'travail.total.tokens_entree', valeur: total.tokens_entree }),
      h(Mesure, { etiquette: 'Tokens en sortie', chemin: 'travail.total.tokens_sortie', valeur: total.tokens_sortie }),
      h(Mesure, { etiquette: 'Coût', chemin: 'travail.total.cout_usd', valeur: total.cout_usd })
    ),
    h(
      'ul',
      { style: LISTE },
      liste(d.agents).map((a, i) => {
        const ag = objet(a)
        const base = 'travail.agents.' + i + '.'
        return h(
          'li',
          { key: String(ag.profil ?? i), style: { display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0 } },
          h(Titre, null, String(ag.profil ?? '')),
          h(
            Rangee,
            null,
            h(Mesure, { etiquette: 'Cartes', chemin: base + 'cartes', valeur: ag.cartes }),
            h(Mesure, { etiquette: 'Entrée', chemin: base + 'tokens_entree', valeur: ag.tokens_entree }),
            h(Mesure, { etiquette: 'Sortie', chemin: base + 'tokens_sortie', valeur: ag.tokens_sortie }),
            h(Mesure, { etiquette: 'Coût', chemin: base + 'cout_usd', valeur: ag.cout_usd })
          )
        )
      })
    )
  )
}

function CorpsPulse({ d }) {
  return h(
    Rangee,
    null,
    h(Mesure, { etiquette: 'Routines', chemin: 'pulse.routines', valeur: d.routines }),
    h(Mesure, { etiquette: 'Actives', chemin: 'pulse.actives', valeur: d.actives }),
    h(Mesure, { etiquette: 'En échec', chemin: 'pulse.en_echec', valeur: d.en_echec })
  )
}

function CorpsArmurerie({ d }) {
  return h(
    Rangee,
    null,
    h(Mesure, { etiquette: 'Outils', chemin: 'armurerie.outils', valeur: d.outils }),
    h(Mesure, { etiquette: 'Skills', chemin: 'armurerie.skills', valeur: d.skills })
  )
}

// Du registre personnel, la page ne lit que le compte, rien d'autre.
function CorpsPersonnel({ d }) {
  return h(Mesure, { etiquette: 'Fiches personnelles', chemin: 'personnel.compte', valeur: d.compte })
}

const CORPS = {
  effet: CorpsEffet,
  attente: CorpsAttente,
  quetes: CorpsQuetes,
  cartes: CorpsCartes,
  travail: CorpsTravail,
  pulse: CorpsPulse,
  armurerie: CorpsArmurerie,
  personnel: CorpsPersonnel
}

function titreDe(w, principal) {
  return w.id === 'attente' && principal ? w.titre + ' ' + principal : w.titre
}

function Widget({ w, place, fraicheur, principal }) {
  const Corps = CORPS[w.id]
  const bord = fraicheur.statut === 'coupee' ? 'dashed' : 'solid'
  const texteFraicheur =
    LIBELLES[fraicheur.statut] + (fraicheur.age !== null ? ' · ' + texteAge(fraicheur.age) : '')
  const corps = fraicheur.donnees
    ? w.id === 'personnel'
      ? h(CorpsPersonnel, { d: { compte: fraicheur.donnees.compte } })
      : h(Corps, { d: fraicheur.donnees, principal })
    : h('div', { style: DISCRET }, 'Source coupée : aucune donnée affichée.')
  return h(
    'section',
    {
      'data-widget': w.id,
      'data-colonne': place.colonne,
      'data-span': place.span,
      'data-rangee': place.rangee,
      style: {
        gridColumn: place.colonne + 1 + ' / span ' + place.span,
        gridRow: String(place.rangee + 1),
        minWidth: 0,
        boxSizing: 'border-box',
        overflowWrap: 'anywhere',
        wordBreak: 'break-word',
        display: 'grid',
        alignContent: 'start',
        gap: 10,
        padding: 12,
        border: '1px ' + bord + ' var(--ui-stroke-secondary)',
        borderRadius: 8
      }
    },
    h(
      'header',
      { style: { display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '4px 12px' } },
      h('h2', { style: { margin: 0, fontSize: '1rem' } }, titreDe(w, principal)),
      h('span', { 'data-fraicheur': fraicheur.statut, style: DISCRET }, texteFraicheur)
    ),
    corps
  )
}

function Bandeau({ cle, texte }) {
  return h(
    'div',
    {
      role: 'alert',
      'data-bandeau': cle,
      style: {
        ...TEXTE_LONG,
        padding: '8px 12px',
        border: '1px dashed var(--ui-accent)',
        borderRadius: 8,
        fontSize: '0.8125rem'
      }
    },
    texte
  )
}

function bandeauxDe(instantane) {
  if (!instantane) {
    return [{ cle: 'instantane', texte: "L'instantané est injoignable : aucune donnée affichée." }]
  }
  return Object.entries(objet(instantane.sources))
    .filter(([, s]) => objet(s).statut === 'coupee')
    .map(([cle, s]) => {
      const src = objet(s)
      const detail = src.erreur ? ' (' + String(src.erreur) + ')' : ''
      return { cle, texte: String(src.libelle || cle) + ' : source coupée' + detail }
    })
}

// Le volet se mesure sur lui-même par ResizeObserver, jamais sur la fenêtre.
function useLargeurDuVolet(ref) {
  const [largeur, setLargeur] = useState(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    const lire = (w) => setLargeur(Math.round(w))
    lire(el.getBoundingClientRect().width)
    const obs = new ResizeObserver((entrees) => {
      const e = entrees && entrees[0]
      if (e && e.contentRect) lire(e.contentRect.width)
    })
    obs.observe(el)
    return () => obs.disconnect()
  }, [])
  return largeur
}

function Page({ api }) {
  const volet = useRef(null)
  const largeur = useLargeurDuVolet(volet)
  const [intervalle, setIntervalle] = useState(DEFAUTS.rafraichir_s)
  const requete = useQuery({
    queryKey: ['orion', 'instantane'],
    queryFn: () => api.rest('/instantane'),
    refetchInterval: Math.max(5, intervalle) * 1000,
    retry: false
  })
  const { data, status, dataUpdatedAt } = requete
  const injoignable = status === 'error' || (status === 'success' && !instantaneValide(data))
  const instantane = status === 'success' && !injoignable ? data : null
  const reg = reglages(instantane && instantane.page)
  useEffect(() => {
    if (instantane) setIntervalle(reg.rafraichir_s)
  }, [instantane && reg.rafraichir_s])

  const enveloppe = { ref: volet, style: { width: '100%', minWidth: 0 } }
  if (largeur === null) return h('div', enveloppe)

  const maintenant = Date.now()
  const colonnes = colonnesPour(largeur, reg.largeur_min, reg.colonnes_max)
  const places = placer(colonnes)
  const chargement = status === 'pending'
  const principal = instantane && instantane.principal ? String(instantane.principal) : ''
  const bandeaux = chargement ? [] : bandeauxDe(instantane)
  return h(
    'div',
    { ...enveloppe, 'data-maj': dataUpdatedAt || 0 },
    bandeaux.length
      ? h(
          'div',
          { style: { display: 'flex', flexDirection: 'column', gap: 8, padding: MARGE + 'px ' + MARGE + 'px 0', boxSizing: 'border-box' } },
          bandeaux.map((b) => h(Bandeau, { key: b.cle, cle: b.cle, texte: b.texte }))
        )
      : null,
    h(
      'div',
      {
        'data-orion': 'page',
        'data-largeur': largeur,
        'data-colonnes': colonnes,
        'data-marge': MARGE,
        'data-gouttiere': GOUTTIERE,
        style: {
          display: 'grid',
          gridTemplateColumns: 'repeat(' + colonnes + ', minmax(0, 1fr))',
          gap: GOUTTIERE,
          padding: MARGE,
          boxSizing: 'border-box',
          width: '100%'
        }
      },
      places.map((place) => {
        const w = WIDGETS.find((x) => x.id === place.id)
        const fraicheur = fraicheurDe(instantane, w.id, reg.perimee_apres_s, maintenant)
        return h(Widget, { key: w.id, w, place, fraicheur, principal })
      })
    )
  )
}

export default {
  id: 'orion',
  name: 'orion',
  register(ctx) {
    ctx.registerMany([
      { id: 'page', area: ROUTES_AREA, data: { path: '/orion' }, render: () => h(Page, { api: ctx }) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, data: { path: '/orion', label: 'orion', codicon: 'dashboard' } }
    ])
  }
}
