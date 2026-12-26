/** Bookshop tools are an option: 'librairie' when enabled, 'lecteur' otherwise. */
export type WorkspaceProfile = 'librairie' | 'lecteur'

const WORKSPACE_STORAGE_KEY = 'narrativelens:workspace'

/** Off unless the user explicitly chose the bookshop workspace. */
export function getStoredWorkspace(): WorkspaceProfile {
  try {
    return localStorage.getItem(WORKSPACE_STORAGE_KEY) === 'librairie' ? 'librairie' : 'lecteur'
  } catch {
    return 'lecteur'
  }
}

export function setStoredWorkspace(profile: WorkspaceProfile): void {
  try {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, profile)
  } catch {
    // Storage can be blocked: the choice then lasts for this visit only.
  }
}

export type BookTab = 'questions' | 'lire' | 'personnages' | 'fiche'
export type SettingsSection = 'accueil' | 'utilisateurs' | 'qualite' | 'technique'
export type ShopSection = 'conseil' | 'carton' | 'suivi'

export type Route =
  | { page: 'livres' }
  | { page: 'trouver' }
  /** `detail` is the open chapter in Lire, or the chosen view in Personnages. */
  | { page: 'livre'; id: string; tab: BookTab; detail?: string }
  | { page: 'reglages'; section: SettingsSection }
  | { page: 'librairie'; section: ShopSection; id?: string }

export const BOOK_TABS: { id: BookTab; label: string }[] = [
  { id: 'questions', label: 'Questions' },
  { id: 'lire', label: 'Lire' },
  { id: 'personnages', label: 'Personnages' },
  { id: 'fiche', label: 'Fiche' },
]
const SETTINGS_SECTIONS: SettingsSection[] = ['accueil', 'utilisateurs', 'qualite', 'technique']
const SHOP_SECTIONS: ShopSection[] = ['conseil', 'carton', 'suivi']

const decode = (value: string) => { try { return decodeURIComponent(value) } catch { return value } }
const oneOf = <T extends string>(values: T[], value: string | undefined): T => values.find(item => item === value) ?? values[0]

/** Reads a location hash. Anything unknown opens the book list. */
export function parseRoute(hash: string): Route {
  const [page, first, second, third] = hash.replace(/^#?\/?/, '').split('/').filter(Boolean).map(decode)
  if (page === 'trouver') return { page }
  if (page === 'livre' && first) {
    return { page, id: first, tab: oneOf(BOOK_TABS.map(tab => tab.id), second), ...(third ? { detail: third } : {}) }
  }
  if (page === 'reglages') return { page, section: oneOf(SETTINGS_SECTIONS, first) }
  if (page === 'librairie') return { page, section: oneOf(SHOP_SECTIONS, first), ...(second ? { id: second } : {}) }
  return { page: 'livres' }
}

export function routeHash(route: Route): string {
  const parts: string[] = [route.page]
  if (route.page === 'livre') parts.push(route.id, route.tab, route.detail ?? '')
  if (route.page === 'reglages' && route.section !== 'accueil') parts.push(route.section)
  if (route.page === 'librairie') parts.push(route.section, route.id ?? '')
  return `#/${parts.filter(Boolean).map(encodeURIComponent).join('/')}`
}

/** The page actually shown: restricted pages fall back to their nearest open parent. */
export function allowedRoute(route: Route, access: { shopTools: boolean; admin: boolean }): Route {
  if (route.page === 'librairie' && !access.shopTools) return { page: 'livres' }
  if (route.page === 'reglages' && route.section === 'utilisateurs' && !access.admin) return { page: 'reglages', section: 'accueil' }
  return route
}

export type NavItem = { label: string; route: Route }

/** Header entries; adding a book stays a button. */
export function mainNav(shopTools: boolean): NavItem[] {
  return [
    { label: 'Mes livres', route: { page: 'livres' } },
    { label: 'Trouver un livre', route: { page: 'trouver' } },
    ...(shopTools ? [{ label: 'Librairie', route: { page: 'librairie', section: 'conseil' } as Route }] : []),
    { label: 'Réglages', route: { page: 'reglages', section: 'accueil' } },
  ]
}

/** Header entry to highlight; a book belongs to “Mes livres”. */
export const navPage = (route: Route): Route['page'] => (route.page === 'livre' ? 'livres' : route.page)
