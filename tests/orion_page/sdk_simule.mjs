// A2 : @hermes/plugin-sdk dans l'hôte simulé. Les noms exportés sont ceux de la SDK
// installée (/home/exemple/.hermes/hermes-agent/apps/desktop/src/sdk/index.ts, exports
// de valeur). Les composants rendent un élément natif « ui:<Nom> » qui garde leurs props.
// La fenêtre simulée est large (2560) : seule la mesure du volet donne la bonne largeur.
// Ce fichier appartient aux tests : le soldat ne le récrit pas.

import { SYM_EL, createContext, useState } from './react_simule.mjs'

function H() {
  const h = globalThis.__HOTE__
  if (!h) throw new Error('hôte simulé absent')
  return h
}

function composant(nom) {
  const C = (props) => {
    const { children, ...reste } = props || {}
    return { $$typeof: SYM_EL, type: 'ui:' + nom, props: { ...reste, children }, key: null }
  }
  Object.defineProperty(C, 'name', { value: nom })
  return C
}

// Les atomes (nanostores) et useValue.
export function atom(initial) {
  let v = initial
  const abonnes = new Set()
  return {
    get: () => v,
    get value() {
      return v
    },
    set(n) {
      v = n
      abonnes.forEach((f) => f(v))
    },
    subscribe(f) {
      abonnes.add(f)
      f(v)
      return () => abonnes.delete(f)
    },
    listen(f) {
      abonnes.add(f)
      return () => abonnes.delete(f)
    },
  }
}

export function computed(sources, fn) {
  const liste = Array.isArray(sources) ? sources : [sources]
  const calc = () => fn(...liste.map((s) => s.get()))
  return {
    get: calc,
    get value() {
      return calc()
    },
    set() {},
    subscribe(f) {
      f(calc())
      return () => {}
    },
    listen() {
      return () => {}
    },
  }
}

export function useValue(a) {
  H().lectures.push('useValue')
  return a && typeof a.get === 'function' ? a.get() : undefined
}

// La fenêtre est large ; un volet étroit ne se voit qu'en mesurant le volet.
const etat = {
  viewport: atom({ width: 2560, height: 1440, narrow: false }),
  gateway: atom('open'),
  profile: atom('default'),
  focusedSessionProfile: atom('default'),
  model: atom('modele-simule'),
  cwd: atom('/tmp'),
  busy: atom(false),
  awaitingResponse: atom(false),
  busyBySession: atom({}),
  activeSessionId: atom(null),
  focusedSessionId: atom(null),
  focusedStoredSessionId: atom(null),
  focusedUsage: atom(null),
}

const etatSurveille = new Proxy(etat, {
  get(cible, cle) {
    if (typeof cle === 'string') H().lectures.push('host.state.' + cle)
    return cible[cle]
  },
})

export const host = {
  state: etatSurveille,
  notify(n) {
    H().notifications.push(n)
    return 'n'
  },
  notifyError(e, m) {
    H().notifications.push({ kind: 'error', message: String(m || e) })
  },
  navigate(p) {
    H().navigations.push(p)
  },
  onEvent() {
    return () => {}
  },
  request(methode) {
    H().appels_host.push(String(methode))
    return Promise.reject(new Error('host.request non simulé'))
  },
  logs: { tail: () => () => {} },
  status: () => Promise.resolve({}),
  restartGateway: () => Promise.resolve(),
  settings: { get: () => undefined, subscribe: () => () => {} },
  composer: {},
  sessions: {},
  skills: {},
  toolsets: {},
  profiles: {},
  pluginDecisions: {},
  i18n: { registerAppLocale: () => () => {} },
}

// React Query simulé : une entrée par clé, la requête part au premier rendu.
export function useQuery(opts) {
  const h = H()
  useState(0)
  const cle = JSON.stringify(opts.queryKey ?? null)
  const ri = opts.refetchInterval
  h.requetes.push({
    queryKey: cle,
    refetchInterval: typeof ri === 'function' ? 'fonction' : ri ?? null,
    enabled: opts.enabled !== false,
  })
  let entree = h.cache.get(cle)
  if (!entree && opts.enabled !== false) {
    entree = { status: 'pending', data: undefined, error: null }
    h.cache.set(cle, entree)
    const p = Promise.resolve()
      .then(() => opts.queryFn({ queryKey: opts.queryKey, signal: new AbortController().signal, meta: opts.meta }))
      .then(
        (d) => {
          entree.status = 'success'
          entree.data = opts.select ? opts.select(d) : d
        },
        (e) => {
          entree.status = 'error'
          entree.error = e
        }
      )
      .finally(() => {
        h.marquerSale()
      })
    h.suivre(p)
  }
  const e = entree || { status: 'pending', data: undefined, error: null }
  return {
    data: e.data,
    error: e.error,
    status: e.status,
    isLoading: e.status === 'pending',
    isPending: e.status === 'pending',
    isError: e.status === 'error',
    isSuccess: e.status === 'success',
    isFetching: false,
    isRefetching: false,
    dataUpdatedAt: e.status === 'success' ? Date.now() : 0,
    errorUpdatedAt: e.status === 'error' ? Date.now() : 0,
    refetch: async () => ({ data: e.data, error: e.error }),
  }
}

export function useMutation(opts = {}) {
  return {
    mutate: (v) => H().mutations.push(v),
    mutateAsync: async (v) => {
      H().mutations.push(v)
      return undefined
    },
    isPending: false,
    isError: false,
    isSuccess: false,
    reset() {},
    ...{ options: Object.keys(opts) },
  }
}

export const queryClient = {
  invalidateQueries() {
    return Promise.resolve()
  },
  refetchQueries() {
    return Promise.resolve()
  },
  getQueryData(k) {
    const e = H().cache.get(JSON.stringify(k))
    return e ? e.data : undefined
  },
  setQueryData() {},
  cancelQueries() {
    return Promise.resolve()
  },
}

export function useQueryClient() {
  return queryClient
}

// Les aires (valeurs de la SDK installée).
export const PANES_AREA = 'panes'
export const ROUTES_AREA = 'routes'
export const SIDEBAR_NAV_AREA = 'sidebar.nav'
export const SIDEBAR_PROFILE_GROUP_HEADER_AREA = 'sidebar.profileGroupHeader'
export const WORKSPACE_PAGE_HEADER_AREA = 'workspace.pageHeader'
export const STATUSBAR_AREAS = { left: 'statusBar.left', right: 'statusBar.right' }
export const TITLEBAR_AREAS = { center: 'titleBar.center', left: 'titleBar.left', right: 'titleBar.right' }
export const PALETTE_AREA = 'palette'
export const KEYBINDS_AREA = 'keybinds'
export const THEMES_AREA = 'themes'
export const SETTINGS_PLUGINS_AREA = 'settings.plugins'
export const MODEL_MENU_ROW_AREA = 'modelMenu.row'
export const CHAT_EMPTY_AREA = 'chat.empty'
export const SIDEBAR_NAV_PREFS_AREA = 'sidebarNav.prefs'
export const TRANSCRIPT_DIRECTIVE_AREA = 'transcript.directive'
export const APPEARANCE_AREAS = { extra: 'appearance.extra' }
export const COMPOSER_AREAS = {}
export const SESSION_ROW_AREAS = {}
export const PLUGIN_APP_ACTIONS = {}
export const PROFILE_SWATCHES = []
export const REASONING_EFFORTS = []
export const REASONING_EFFORT_VALUES = []
export const DEFAULT_REASONING_EFFORT = 'medium'
export const APPROVAL_RESPOND_TIMEOUT_MS = 60000
export const DEFAULT_SESSION_HYDRATION_TIMEOUT_MS = 20000
export const BOT_CHAT_SESSION_HYDRATION_TIMEOUT_MS = 60000
export const HYDRATION_SYNC_BADGE_TIMEOUT_MS = 30000
export const SIDEBAR_ROW_LEAD = ''
export const SIDEBAR_TRUNCATED_LEADING = ''

// Les composants du kit.
export const Badge = composant('Badge')
export const Blobatar = composant('Blobatar')
export const Button = composant('Button')
export const CapabilitiesView = composant('CapabilitiesView')
export const Checkbox = composant('Checkbox')
export const Codicon = composant('Codicon')
export const ColorSwatches = composant('ColorSwatches')
export const ConfirmDialog = composant('ConfirmDialog')
export const ConnectionGlyph = composant('ConnectionGlyph')
export const ConnectorsTab = composant('ConnectorsTab')
export const ContextMenu = composant('ContextMenu')
export const ContextMenuCheckboxItem = composant('ContextMenuCheckboxItem')
export const ContextMenuContent = composant('ContextMenuContent')
export const ContextMenuItem = composant('ContextMenuItem')
export const ContextMenuSeparator = composant('ContextMenuSeparator')
export const ContextMenuSub = composant('ContextMenuSub')
export const ContextMenuSubContent = composant('ContextMenuSubContent')
export const ContextMenuSubTrigger = composant('ContextMenuSubTrigger')
export const ContextMenuTrigger = composant('ContextMenuTrigger')
export const Contribute = composant('Contribute')
export const CopyButton = composant('CopyButton')
export const DecodeText = composant('DecodeText')
export const Dialog = composant('Dialog')
export const DialogContent = composant('DialogContent')
export const DialogDescription = composant('DialogDescription')
export const DialogFooter = composant('DialogFooter')
export const DialogHeader = composant('DialogHeader')
export const DialogTitle = composant('DialogTitle')
export const DialogTrigger = composant('DialogTrigger')
export const DisclosureCaret = composant('DisclosureCaret')
export const DropdownMenu = composant('DropdownMenu')
export const DropdownMenuContent = composant('DropdownMenuContent')
export const DropdownMenuItem = composant('DropdownMenuItem')
export const DropdownMenuSeparator = composant('DropdownMenuSeparator')
export const DropdownMenuTrigger = composant('DropdownMenuTrigger')
export const EmptyState = composant('EmptyState')
export const ErrorState = composant('ErrorState')
export const FadeScroll = composant('FadeScroll')
export const GlyphSpinner = composant('GlyphSpinner')
export const Input = composant('Input')
export const Kbd = composant('Kbd')
export const KbdGroup = composant('KbdGroup')
export const ListRow = composant('ListRow')
export const Loader = composant('Loader')
export const LocalizedTabTitle = composant('LocalizedTabTitle')
export const LogView = composant('LogView')
export const MessageTextContent = composant('MessageTextContent')
export const ModelCatalogMenu = composant('ModelCatalogMenu')
export const PanelAction = composant('PanelAction')
export const PanelAddButton = composant('PanelAddButton')
export const PanelBlock = composant('PanelBlock')
export const PanelBody = composant('PanelBody')
export const PanelDetail = composant('PanelDetail')
export const PanelEmpty = composant('PanelEmpty')
export const PanelHeader = composant('PanelHeader')
export const PanelList = composant('PanelList')
export const PanelListRow = composant('PanelListRow')
export const PanelMeta = composant('PanelMeta')
export const PanelPill = composant('PanelPill')
export const PanelRowMenu = composant('PanelRowMenu')
export const PanelSectionLabel = composant('PanelSectionLabel')
export const Popover = composant('Popover')
export const PopoverContent = composant('PopoverContent')
export const PopoverTrigger = composant('PopoverTrigger')
export const RowButton = composant('RowButton')
export const SandboxedFrame = composant('SandboxedFrame')
export const ScrollArea = composant('ScrollArea')
export const SearchField = composant('SearchField')
export const SegmentedControl = composant('SegmentedControl')
export const Select = composant('Select')
export const SelectContent = composant('SelectContent')
export const SelectItem = composant('SelectItem')
export const SelectTrigger = composant('SelectTrigger')
export const SelectValue = composant('SelectValue')
export const Separator = composant('Separator')
export const SessionStatusDot = composant('SessionStatusDot')
export const SidebarRowLead = composant('SidebarRowLead')
export const Skeleton = composant('Skeleton')
export const StatusDot = composant('StatusDot')
export const Streamdown = composant('Streamdown')
export const Switch = composant('Switch')
export const Tabs = composant('Tabs')
export const TabsList = composant('TabsList')
export const TabsTrigger = composant('TabsTrigger')
export const Textarea = composant('Textarea')
export const Tip = composant('Tip')
export const ToggleRow = composant('ToggleRow')
export const ToolsetConfigPanel = composant('ToolsetConfigPanel')
export const Tooltip = composant('Tooltip')
export const TooltipContent = composant('TooltipContent')
export const TooltipProvider = composant('TooltipProvider')
export const TooltipTrigger = composant('TooltipTrigger')
export const Wordmark = composant('Wordmark')
export const WorkspacePageHeaderControl = composant('WorkspacePageHeaderControl')
export const ModelMenuCloseContext = createContext(null)

export const icons = new Proxy(
  {},
  {
    get(_, cle) {
      return typeof cle === 'string' ? composant('icon:' + cle) : undefined
    },
  }
)

// Les aides.
export function cn(...parts) {
  return parts.flat(Infinity).filter((p) => typeof p === 'string' && p).join(' ')
}
export function haptic() {}
function texteDate(d) {
  const t = d instanceof Date ? d : new Date(d)
  return Number.isNaN(t.getTime()) ? '' : t.toISOString()
}
export const relativeTime = texteDate
export const fmtDateTime = texteDate
export const fmtDayTime = texteDate
export const formatAgo = texteDate
export function coarseElapsed(ms) {
  return String(Math.round(Number(ms) / 1000)) + ' s'
}
export function compactNumber(n) {
  return String(n)
}
export function profileColor() {
  return 'var(--ui-accent)'
}
export function profileColorSoft() {
  return 'var(--ui-accent)'
}
export function useI18n() {
  return { t: (k) => k, locale: 'fr' }
}
export const usePluginI18n = useI18n
export function translateNow(k) {
  return k
}
export function useTheme() {
  return { theme: {}, name: 'simule' }
}
export function requestTheme() {}
export function retintTheme(t) {
  return t
}
export function themeHue() {
  return 0
}
export const $accentOverride = atom(null)
export function setAccentOverride() {}
export function contrastRatio() {
  return null
}
export function readableOn() {
  return 'var(--ui-text-secondary)'
}
export function hexToOklch() {
  return { l: 0, c: 0, h: 0 }
}
export function oklchToHex() {
  return 'var(--ui-accent)'
}
export function oklchToSrgb255() {
  return [0, 0, 0]
}
export function mixOklab(a) {
  return a
}
export function maxChroma() {
  return 0
}
export function hueDelta() {
  return 0
}
export function normalizeHex(x) {
  return x
}
export function evaluateRuntimeReadiness() {
  return { ready: true }
}
export function catalogProviderMatches() {
  return false
}
export function captureGatewayFileDownload() {
  return async () => {}
}
export function gatewayActivationEpoch() {
  return 1
}
export function createBudgetedLoop() {
  return { start() {}, stop() {} }
}
export function useGrabScroll() {
  return { ref: { current: null } }
}
export function pluginSettingsHref(id) {
  return '/settings/plugins/' + id
}
export function blobatarSvg() {
  return ''
}
export function ackStoredSessionId() {}
export function forgetSessionUnread() {}
export function markSessionUnreadFinished() {}
export function formatModifierToken(t) {
  return t
}
export function isSubmitEnter() {
  return false
}
export function nextRunOverdueMs() {
  return 0
}
export function reasoningEffortLabel(x) {
  return String(x)
}
export function resolveSiblingWsUrl() {
  return ''
}
export function surfaceModelSwitchConfirm() {}
export class LruCache {
  constructor() {
    this.m = new Map()
  }
  get(k) {
    return this.m.get(k)
  }
  set(k, v) {
    this.m.set(k, v)
  }
}
