// A2 : l'hôte simulé du Desktop. Il charge plugins/orion/desktop/plugin.js avec la SDK,
// React et react/jsx-runtime simulés (et rien d'autre), monte la page déclarée, la rend
// dans un volet d'une largeur donnée sous une fenêtre de 2560, et rend en JSON l'arbre
// rendu et ce que le plugin a touché. Entrée : un scénario JSON sur l'entrée standard.
// Ce fichier appartient aux tests : le soldat ne le récrit pas.

import { readFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { pathToFileURL } from 'node:url'
import { dirname, join } from 'node:path'

const ICI = dirname(new URL(import.meta.url).pathname)
const URL_SDK = pathToFileURL(join(ICI, 'sdk_simule.mjs')).href
const URL_REACT = pathToFileURL(join(ICI, 'react_simule.mjs')).href
const URL_JSX = pathToFileURL(join(ICI, 'jsx_simule.mjs')).href
const PERMIS = { '@hermes/plugin-sdk': URL_SDK, react: URL_REACT, 'react/jsx-runtime': URL_JSX }

const scenario = JSON.parse(readFileSync(0, 'utf8'))
const URL_PLUGIN = pathToFileURL(scenario.plugin).href

const sortie = {
  erreurs: [],
  imports_refuses: [],
  contributions: [],
  appels_rest: [],
  appels_host: [],
  appels_fetch: [],
  requetes: [],
  intervalles: [],
  lectures: [],
  match_media: [],
  document: { ajouts_head: 0, ajouts_body: 0, crees: [], inner_html: 0 },
  observateurs: { crees: 0, observes: 0, actifs: 0 },
  ecouteurs: { fenetre: 0, document: 0 },
  captures: {},
  demontages: [],
}

registerHooks({
  resolve(spec, contexte, suivant) {
    if (contexte.parentURL === URL_PLUGIN) {
      if (Object.hasOwn(PERMIS, spec)) return { url: PERMIS[spec], format: 'module', shortCircuit: true }
      sortie.imports_refuses.push(spec)
      throw new Error('import interdit dans un plugin du Desktop : ' + spec)
    }
    if (Object.hasOwn(PERMIS, spec)) return { url: PERMIS[spec], format: 'module', shortCircuit: true }
    return suivant(spec, contexte)
  },
  load(url, contexte, suivant) {
    if (url.split('?')[0] === URL_PLUGIN) {
      return { format: 'module', source: readFileSync(scenario.plugin, 'utf8'), shortCircuit: true }
    }
    return suivant(url, contexte)
  },
})

process.on('unhandledRejection', (e) => {
  sortie.erreurs.push('promesse rejetée sans capture : ' + String(e && e.message ? e.message : e))
})

// Le temps est figé à scenario.maintenant.
const MAINTENANT = Date.parse(scenario.maintenant)
const DateReelle = Date
class DateFigee extends DateReelle {
  constructor(...a) {
    if (a.length === 0) super(MAINTENANT)
    else super(...a)
  }
  static now() {
    return MAINTENANT
  }
}
globalThis.Date = DateFigee

// L'état de l'hôte.
const attentes = new Set()
const hote = {
  largeur: 0,
  cache: new Map(),
  requetes: [],
  lectures: sortie.lectures,
  notifications: [],
  navigations: [],
  appels_host: sortie.appels_host,
  mutations: [],
  rendu: null,
  marquerSale() {
    if (hote.rendu) hote.rendu.sale = true
  },
  suivre(p) {
    attentes.add(p)
    p.finally(() => attentes.delete(p)).catch(() => {})
    return p
  },
}
globalThis.__HOTE__ = hote

// Le DOM simulé.
class NoeudSimule {
  constructor(tag, nom) {
    this.tagName = String(tag).toUpperCase()
    this.nom = nom || null
    this.style = {}
    this.dataset = {}
    this.children = []
    this.classList = { add() {}, remove() {}, toggle() {}, contains: () => false }
  }
  appendChild(n) {
    if (this.nom === 'head') sortie.document.ajouts_head++
    if (this.nom === 'body') sortie.document.ajouts_body++
    this.children.push(n)
    return n
  }
  append(...ns) {
    ns.forEach((n) => this.appendChild(n))
  }
  prepend(...ns) {
    ns.forEach((n) => this.appendChild(n))
  }
  insertBefore(n) {
    return this.appendChild(n)
  }
  removeChild(n) {
    this.children = this.children.filter((x) => x !== n)
    return n
  }
  remove() {}
  setAttribute() {}
  getAttribute() {
    return null
  }
  addEventListener() {}
  removeEventListener() {}
  querySelector() {
    return null
  }
  querySelectorAll() {
    return []
  }
  set innerHTML(v) {
    sortie.document.inner_html++
  }
  get innerHTML() {
    return ''
  }
}

class ElementMesure extends NoeudSimule {
  constructor() {
    super('div')
    this.ownerDocument = null
  }
  get clientWidth() {
    return hote.largeur
  }
  get offsetWidth() {
    return hote.largeur
  }
  get scrollWidth() {
    return hote.largeur
  }
  get clientHeight() {
    return 900
  }
  get offsetHeight() {
    return 900
  }
  getBoundingClientRect() {
    const w = hote.largeur
    return { x: 0, y: 0, left: 0, top: 0, width: w, height: 900, right: w, bottom: 900 }
  }
  getClientRects() {
    return [this.getBoundingClientRect()]
  }
  contains() {
    return false
  }
  closest() {
    return null
  }
  scrollTo() {}
  scrollIntoView() {}
  focus() {}
  blur() {}
}

const ecouteurs = { fenetre: new Map(), document: new Map() }
function compterEcouteur(genre, delta) {
  sortie.ecouteurs[genre] += delta
}

const documentSimule = new NoeudSimule('#document')
documentSimule.head = new NoeudSimule('head', 'head')
documentSimule.body = new NoeudSimule('body', 'body')
documentSimule.documentElement = Object.assign(new NoeudSimule('html'), { clientWidth: 2560, clientHeight: 1440 })
documentSimule.createElement = (tag) => {
  sortie.document.crees.push(String(tag))
  return new NoeudSimule(tag)
}
documentSimule.createElementNS = (_, tag) => documentSimule.createElement(tag)
documentSimule.createTextNode = (t) => ({ textContent: String(t) })
documentSimule.getElementById = () => null
documentSimule.addEventListener = () => compterEcouteur('document', 1)
documentSimule.removeEventListener = () => compterEcouteur('document', -1)
documentSimule.write = () => {
  sortie.document.inner_html++
}
documentSimule.visibilityState = 'visible'
documentSimule.hidden = false

// ResizeObserver simulé : tout élément observé mesure la largeur du volet.
const observateurs = new Set()
const fileObservations = []
class ResizeObserverSimule {
  constructor(cb) {
    this.cb = cb
    this.cibles = new Set()
    sortie.observateurs.crees++
    observateurs.add(this)
  }
  observe(el) {
    if (!this.cibles.has(el)) {
      this.cibles.add(el)
      sortie.observateurs.observes++
    }
    fileObservations.push([this, el])
  }
  unobserve(el) {
    this.cibles.delete(el)
  }
  disconnect() {
    this.cibles.clear()
  }
}
function entreeMesure(el) {
  const w = hote.largeur
  return {
    target: el,
    contentRect: { x: 0, y: 0, left: 0, top: 0, width: w, height: 900, right: w, bottom: 900 },
    contentBoxSize: [{ inlineSize: w, blockSize: 900 }],
    borderBoxSize: [{ inlineSize: w, blockSize: 900 }],
    devicePixelContentBoxSize: [{ inlineSize: w * 2, blockSize: 1800 }],
  }
}
function viderObservations() {
  let fait = false
  while (fileObservations.length) {
    const [obs, el] = fileObservations.shift()
    if (!obs.cibles.has(el)) continue
    fait = true
    try {
      obs.cb([entreeMesure(el)], obs)
    } catch (e) {
      sortie.erreurs.push('rappel de ResizeObserver : ' + String(e && e.stack ? e.stack : e))
    }
  }
  return fait
}
function observationsActives() {
  let n = 0
  for (const o of observateurs) n += o.cibles.size
  return n
}

// La fenêtre simulée : 2560 de large.
function evaluerMedia(q) {
  sortie.match_media.push(String(q))
  let ok = true
  for (const m of String(q).matchAll(/\((min|max)-width:\s*(\d+(?:\.\d+)?)px\)/g)) {
    const v = Number(m[2])
    ok = ok && (m[1] === 'min' ? 2560 >= v : 2560 <= v)
  }
  return { matches: ok, media: String(q), addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }
}
const fenetre = {
  innerWidth: 2560,
  innerHeight: 1440,
  outerWidth: 2560,
  outerHeight: 1440,
  devicePixelRatio: 2,
}
for (const [cle, val] of Object.entries(fenetre)) {
  Object.defineProperty(globalThis, cle, {
    configurable: true,
    get() {
      sortie.lectures.push('window.' + cle)
      return val
    },
  })
}
globalThis.window = globalThis
globalThis.self = globalThis
globalThis.document = documentSimule
globalThis.ResizeObserver = ResizeObserverSimule
globalThis.matchMedia = evaluerMedia
globalThis.getComputedStyle = () => ({ getPropertyValue: () => '', width: hote.largeur + 'px' })
globalThis.requestAnimationFrame = (fn) => {
  const p = new Promise((r) => setTimeout(r, 0)).then(() => fn(Date.now()))
  hote.suivre(p)
  return 1
}
globalThis.cancelAnimationFrame = () => {}
globalThis.addEventListener = () => compterEcouteur('fenetre', 1)
globalThis.removeEventListener = () => compterEcouteur('fenetre', -1)
globalThis.fetch = (u) => {
  sortie.appels_fetch.push(String(u))
  return Promise.reject(new Error('fetch interdit dans l\'hôte simulé'))
}
globalThis.localStorage = undefined
globalThis.sessionStorage = undefined

// Le rendu.
const R = await import(URL_REACT)
const { SYM_EL, Fragment, StrictMode, Suspense } = R

function propPropre(v, chemin, rendu) {
  if (typeof v === 'function') return 'ƒ'
  if (v && typeof v === 'object') {
    if (v.$$typeof === SYM_EL || (Array.isArray(v) && v.some((x) => x && x.$$typeof === SYM_EL))) {
      return { $arbre: rendu.rendre(v, chemin) }
    }
    if (Array.isArray(v)) return v.map((x, i) => propPropre(x, chemin + '.' + i, rendu))
    const o = {}
    for (const [k, x] of Object.entries(v)) o[k] = propPropre(x, chemin + '.' + k, rendu)
    return o
  }
  if (typeof v === 'bigint') return String(v)
  if (typeof v === 'number' && !Number.isFinite(v)) return String(v)
  return v
}

class Rendu {
  constructor(racine) {
    this.racine = racine
    this.etats = new Map()
    this.refs = new Map()
    this.sale = true
    this.effets = []
    this.contextes = []
    this.cur = null
    this.arbre = []
    this.visites = new Set()
  }
  lierRef(ref, chemin) {
    if (!ref) return
    let entree = this.refs.get(chemin)
    if (!entree) {
      entree = { el: new ElementMesure(), fn: null }
      entree.el.ownerDocument = documentSimule
      this.refs.set(chemin, entree)
    }
    if (typeof ref === 'function') {
      if (entree.fn !== ref) {
        if (entree.fn) entree.fn(null)
        entree.fn = ref
        ref(entree.el)
      }
    } else if (typeof ref === 'object' && 'current' in ref) {
      ref.current = entree.el
    }
  }
  rendre(el, chemin) {
    if (el == null || typeof el === 'boolean') return []
    if (typeof el === 'string' || typeof el === 'number' || typeof el === 'bigint') return [String(el)]
    if (Array.isArray(el)) {
      return el.flatMap((c, i) => this.rendre(c, chemin + '.' + (c && c.key != null ? 'k' + c.key : i)))
    }
    if (typeof el === 'object' && el.$$typeof !== SYM_EL) {
      if (typeof el[Symbol.iterator] === 'function') return this.rendre(Array.from(el), chemin)
      throw new Error('objet non rendable : ' + JSON.stringify(Object.keys(el)))
    }
    if (typeof el !== 'object') return [String(el)]
    const { type, props } = el
    if (type === Fragment || type === StrictMode || type === Suspense) return this.rendre(props.children, chemin + '/f')
    if (type && type.$$fournisseur) {
      this.contextes.push([type.$$fournisseur, props.value])
      try {
        return this.rendre(props.children, chemin + '/p')
      } finally {
        this.contextes.pop()
      }
    }
    if (type && type.$$consommateur) {
      const c = type.$$consommateur
      let v = c._defaut
      for (let k = this.contextes.length - 1; k >= 0; k--) if (this.contextes[k][0] === c) {
        v = this.contextes[k][1]
        break
      }
      return this.rendre(props.children(v), chemin + '/c')
    }
    if (typeof type === 'function') {
      const cle = chemin + '/' + (type.displayName || type.name || 'anonyme') + (el.key != null ? '~' + el.key : '')
      let inst = this.etats.get(cle)
      if (!inst) {
        inst = { hooks: [] }
        this.etats.set(cle, inst)
      }
      this.visites.add(cle)
      const prec = this.cur
      this.cur = { liste: inst.hooks, i: 0 }
      let rendu
      try {
        rendu = type(props)
      } finally {
        this.cur = prec
      }
      return this.rendre(rendu, cle)
    }
    if (typeof type === 'string') {
      const noeud = { t: type, p: {}, e: [] }
      for (const [k, v] of Object.entries(props || {})) {
        if (k === 'children') continue
        if (k === 'ref') {
          this.lierRef(v, chemin + '/' + type)
          continue
        }
        noeud.p[k] = propPropre(v, chemin + '#' + k, this)
      }
      noeud.e = this.rendre(props ? props.children : null, chemin + '/' + type)
      return [noeud]
    }
    throw new Error('type d\'élément inconnu : ' + String(type))
  }
  passe() {
    this.sale = false
    this.visites = new Set()
    this.effets = []
    globalThis.__RENDU__ = this
    this.arbre = this.rendre(this.racine, 'R')
    this.demonterAbsents()
    const tri = [...this.effets.filter((x) => x.genre === 'mise_en_page'), ...this.effets.filter((x) => x.genre === 'effet')]
    for (const { s, fn, deps } of tri) {
      try {
        if (typeof s.cleanup === 'function') s.cleanup()
        const r = fn()
        s.cleanup = typeof r === 'function' ? r : null
        s.deps = deps
        s.premier = false
      } catch (e) {
        sortie.erreurs.push('effet : ' + String(e && e.stack ? e.stack : e))
      }
    }
  }
  demonterAbsents() {
    for (const [cle, inst] of [...this.etats]) {
      if (this.visites.has(cle)) continue
      for (const s of inst.hooks) {
        if (s && s.effet && typeof s.cleanup === 'function') {
          try {
            s.cleanup()
          } catch (e) {
            sortie.erreurs.push('nettoyage : ' + String(e))
          }
          s.cleanup = null
        }
      }
      this.etats.delete(cle)
    }
  }
  toutDemonter() {
    this.visites = new Set()
    this.demonterAbsents()
    for (const [, entree] of this.refs) if (entree.fn) entree.fn(null)
    this.refs.clear()
  }
}

async function apaiser() {
  await Promise.allSettled([...attentes])
  await new Promise((r) => setTimeout(r, 15))
}

async function stabiliser(rendu) {
  for (let tour = 0; tour < 60; tour++) {
    if (rendu.sale) {
      try {
        rendu.passe()
      } catch (e) {
        sortie.erreurs.push('rendu : ' + String(e && e.stack ? e.stack : e))
        return
      }
    }
    const observe = viderObservations()
    await apaiser()
    if (!rendu.sale && !observe && fileObservations.length === 0 && attentes.size === 0) return
  }
  sortie.erreurs.push('rendu instable : soixante passes sans repos')
}

// Le contexte du plugin.
function nouveauContexte() {
  const ctx = {
    source: 'plugin:orion',
    disposers: [],
    minuteurs: new Set(),
  }
  const enregistrer = (c) => {
    const entree = {
      id: c && c.id,
      area: c && c.area,
      title: c && c.title,
      data: propPropre(c && c.data, 'contribution', { rendre: () => [] }),
      a_render: !!(c && typeof c.render === 'function'),
    }
    sortie.contributions.push(entree)
    ctx.contribs = ctx.contribs || []
    ctx.contribs.push(c)
    return () => {}
  }
  const api = {
    source: 'plugin:orion',
    register: enregistrer,
    registerMany: (cs) => {
      cs.forEach(enregistrer)
      return () => {}
    },
    registerSettingsPage: () => () => {},
    rest(chemin, opts) {
      const methode = (opts && opts.method) || 'GET'
      sortie.appels_rest.push({ chemin: String(chemin), methode })
      let p
      if (scenario.echec_rest) p = Promise.reject(new Error('instantané injoignable (simulé)'))
      else if (String(chemin).split('?')[0] === '/instantane' && methode.toUpperCase() === 'GET') {
        p = Promise.resolve(JSON.parse(JSON.stringify(scenario.instantane)))
      } else p = Promise.reject(new Error('route inconnue de l\'hôte simulé : ' + chemin))
      hote.suivre(p)
      return p
    },
    socket: () => () => {},
    onEvent: () => () => {},
    onDispose: (fn) => {
      ctx.disposers.push(fn)
    },
    setTimeout(fn, ms) {
      const p = new Promise((r) => setTimeout(r, 0)).then(() => {
        if (ctx.minuteurs.has(p)) fn()
      })
      ctx.minuteurs.add(p)
      hote.suivre(p)
      return () => ctx.minuteurs.delete(p)
    },
    setInterval(fn, ms) {
      sortie.intervalles.push(Number(ms))
      return () => {}
    },
    addEventListener(cible, type) {
      return () => {}
    },
    os: { notify() {}, openExternal() {}, reveal() {}, clipboard: { writeText() {} } },
    pet: { say() {} },
    storage: (() => {
      const m = new Map()
      return { get: (k, d) => (m.has(k) ? m.get(k) : d), set: (k, v) => m.set(k, v), remove: (k) => m.delete(k) }
    })(),
    i18n: { registerAppLocale: () => () => {} },
    runAction: () => Promise.resolve({ ok: false }),
  }
  ctx.api = api
  return ctx
}

let module
try {
  module = await import(URL_PLUGIN)
} catch (e) {
  sortie.erreurs.push('chargement : ' + String(e && e.message ? e.message : e))
}
const plugin = module && module.default
sortie.plugin = plugin
  ? { id: plugin.id ?? null, name: plugin.name ?? null, a_register: typeof plugin.register === 'function' }
  : null

let montage = null

async function monter(largeur) {
  const ctx = nouveauContexte()
  hote.cache = new Map()
  try {
    plugin.register(ctx.api)
  } catch (e) {
    sortie.erreurs.push('register : ' + String(e && e.stack ? e.stack : e))
    return
  }
  const route = (ctx.contribs || []).find((c) => c && c.area === 'routes' && typeof c.render === 'function')
  if (!route) {
    sortie.erreurs.push('aucune page (aire routes) avec render')
    return
  }
  hote.largeur = largeur
  const Volet = () => route.render()
  const rendu = new Rendu({ $$typeof: SYM_EL, type: Volet, props: {}, key: null })
  hote.rendu = rendu
  montage = { ctx, rendu }
  await stabiliser(rendu)
}

async function demonter() {
  if (!montage) return
  const { ctx, rendu } = montage
  globalThis.__RENDU__ = rendu
  rendu.toutDemonter()
  for (const fn of ctx.disposers) {
    try {
      fn()
    } catch (e) {
      sortie.erreurs.push('onDispose : ' + String(e))
    }
  }
  ctx.minuteurs.clear()
  await apaiser()
  sortie.demontages.push({
    observations_actives: observationsActives(),
    ecouteurs_fenetre: sortie.ecouteurs.fenetre,
    ecouteurs_document: sortie.ecouteurs.document,
  })
  montage = null
  hote.rendu = null
}

if (plugin && typeof plugin.register === 'function') {
  for (const a of scenario.actions || []) {
    if (a.faire === 'monter') await monter(a.largeur)
    else if (a.faire === 'largeur') {
      hote.largeur = a.valeur
      for (const o of observateurs) for (const el of o.cibles) fileObservations.push([o, el])
      if (montage) await stabiliser(montage.rendu)
    } else if (a.faire === 'capturer') {
      sortie.captures[a.nom] = montage
        ? { largeur: hote.largeur, arbre: JSON.parse(JSON.stringify(montage.rendu.arbre)) }
        : null
    } else if (a.faire === 'demonter') await demonter()
  }
} else {
  sortie.erreurs.push('le module n\'exporte pas par défaut un plugin avec register')
}

const vues = new Map()
for (const r of hote.requetes) vues.set(r.queryKey + '|' + r.refetchInterval, r)
sortie.requetes = [...vues.values()]
sortie.observateurs.actifs = observationsActives()
process.stdout.write(JSON.stringify(sortie))
process.exit(0)
