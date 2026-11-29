// A2 : le React de l'hôte simulé. Les éléments sont des objets simples ; les crochets
// délèguent au rendu en cours (globalThis.__RENDU__), que pose hote_simule.mjs.
// Ce fichier appartient aux tests : le soldat ne le récrit pas.

export const SYM_EL = Symbol.for('orion.simule.element')
export const Fragment = Symbol.for('orion.simule.fragment')
export const StrictMode = Symbol.for('orion.simule.strict')
export const Suspense = Symbol.for('orion.simule.suspense')

function rendu() {
  const r = globalThis.__RENDU__
  if (!r || !r.cur) throw new Error('crochet appelé hors du rendu d\'un composant')
  return r
}

function slot() {
  const r = rendu()
  const c = r.cur
  const i = c.i++
  return [c.liste, i, r]
}

function depsChangees(avant, apres) {
  if (!avant || !apres) return true
  if (avant.length !== apres.length) return true
  for (let i = 0; i < avant.length; i++) if (!Object.is(avant[i], apres[i])) return true
  return false
}

export function createElement(type, config, ...enfants) {
  const props = { ...(config || {}) }
  const key = props.key ?? null
  delete props.key
  if (enfants.length === 1) props.children = enfants[0]
  else if (enfants.length > 1) props.children = enfants
  return { $$typeof: SYM_EL, type, props, key }
}

export function jsx(type, config, cle) {
  const props = { ...(config || {}) }
  const key = cle ?? props.key ?? null
  delete props.key
  return { $$typeof: SYM_EL, type, props, key }
}

export const jsxs = jsx
export const jsxDEV = jsx

export function isValidElement(x) {
  return !!x && x.$$typeof === SYM_EL
}

export function cloneElement(el, config, ...enfants) {
  const props = { ...el.props, ...(config || {}) }
  if (enfants.length === 1) props.children = enfants[0]
  else if (enfants.length > 1) props.children = enfants
  return { $$typeof: SYM_EL, type: el.type, props, key: el.key }
}

export function useState(init) {
  const [liste, i, r] = slot()
  if (!(i in liste)) {
    const s = { v: typeof init === 'function' ? init() : init }
    s.set = (n) => {
      const v = typeof n === 'function' ? n(s.v) : n
      if (!Object.is(v, s.v)) {
        s.v = v
        r.sale = true
      }
    }
    liste[i] = s
  }
  return [liste[i].v, liste[i].set]
}

export function useReducer(reducteur, initial, initFn) {
  const [liste, i, r] = slot()
  if (!(i in liste)) {
    const s = { v: initFn ? initFn(initial) : initial }
    s.dispatch = (action) => {
      const v = reducteur(s.v, action)
      if (!Object.is(v, s.v)) {
        s.v = v
        r.sale = true
      }
    }
    liste[i] = s
  }
  return [liste[i].v, liste[i].dispatch]
}

export function useRef(init) {
  const [liste, i] = slot()
  if (!(i in liste)) liste[i] = { current: init === undefined ? null : init }
  return liste[i]
}

export function useMemo(fn, deps) {
  const [liste, i] = slot()
  const s = liste[i]
  if (!s || depsChangees(s.deps, deps)) {
    liste[i] = { v: fn(), deps }
  }
  return liste[i].v
}

export function useCallback(fn, deps) {
  return useMemo(() => fn, deps)
}

function effet(genre, fn, deps) {
  const [liste, i, r] = slot()
  if (!(i in liste)) liste[i] = { effet: true, cleanup: null, deps: undefined, premier: true }
  const s = liste[i]
  if (s.premier || deps === undefined || depsChangees(s.deps, deps)) {
    r.effets.push({ genre, s, fn, deps })
  }
}

export function useEffect(fn, deps) {
  effet('effet', fn, deps)
}

export function useLayoutEffect(fn, deps) {
  effet('mise_en_page', fn, deps)
}

export const useInsertionEffect = useLayoutEffect

export function useContext(contexte) {
  const r = rendu()
  for (let k = r.contextes.length - 1; k >= 0; k--) {
    if (r.contextes[k][0] === contexte) return r.contextes[k][1]
  }
  return contexte._defaut
}

export function createContext(defaut) {
  const contexte = { _defaut: defaut }
  contexte.Provider = { $$fournisseur: contexte }
  contexte.Consumer = { $$consommateur: contexte }
  return contexte
}

export function useSyncExternalStore(abonner, lire) {
  const [liste, i, r] = slot()
  if (!(i in liste)) {
    const s = { effet: true, cleanup: null, deps: [], premier: false }
    const fin = abonner(() => {
      r.sale = true
    })
    s.cleanup = typeof fin === 'function' ? fin : null
    liste[i] = s
  }
  return lire()
}

let compteurId = 0
export function useId() {
  const [liste, i] = slot()
  if (!(i in liste)) liste[i] = { v: ':s' + compteurId++ + ':' }
  return liste[i].v
}

export function useTransition() {
  return [false, (fn) => fn()]
}

export function startTransition(fn) {
  fn()
}

export function useDeferredValue(v) {
  return v
}

export function useImperativeHandle() {}
export function useDebugValue() {}

export function memo(composant) {
  return composant
}

export function forwardRef(rendre) {
  const Composant = (props) => rendre(props, props.ref ?? null)
  Object.defineProperty(Composant, 'name', { value: 'forwardRef' })
  return Composant
}

export function lazy() {
  throw new Error('lazy n\'est pas fourni par l\'hôte simulé')
}

export const Children = {
  toArray(enfants) {
    if (enfants == null) return []
    return Array.isArray(enfants) ? enfants.flat(Infinity) : [enfants]
  },
  map(enfants, fn) {
    return Children.toArray(enfants).map(fn)
  },
  forEach(enfants, fn) {
    Children.toArray(enfants).forEach(fn)
  },
  count(enfants) {
    return Children.toArray(enfants).length
  },
  only(enfants) {
    return Children.toArray(enfants)[0]
  },
}

const React = {
  createElement,
  cloneElement,
  isValidElement,
  Fragment,
  StrictMode,
  Suspense,
  useState,
  useReducer,
  useRef,
  useMemo,
  useCallback,
  useEffect,
  useLayoutEffect,
  useInsertionEffect,
  useContext,
  createContext,
  useSyncExternalStore,
  useId,
  useTransition,
  startTransition,
  useDeferredValue,
  useImperativeHandle,
  useDebugValue,
  memo,
  forwardRef,
  lazy,
  Children,
}

export default React
