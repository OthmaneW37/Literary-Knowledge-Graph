export type Section =
  | 'Comptoir'
  | 'Discussion'
  | 'Fiche éditoriale'
  | 'Chapitres'
  | 'Graphe'
  | 'Personnages'
  | 'Recherche'
  | 'Bibliothèque'
  | 'Explorer'
  | 'Évaluation'
  | 'Aperçu'
  | 'Utilisateurs'

export type WorkspaceProfile = 'librairie' | 'lecteur'

export type NavGroupId = 'comptoir' | 'atelier' | 'bibliotheque' | 'fonds' | 'qualite'

export type NavSectionItem = {
  id: Section
  label: string
}

export type NavGroup = {
  id: NavGroupId
  numeral: string
  label: string
  secondary?: boolean
  sections: NavSectionItem[]
}

const WORKSPACE_STORAGE_KEY = 'narrativelens:workspace'

export function getStoredWorkspace(): WorkspaceProfile {
  try {
    return localStorage.getItem(WORKSPACE_STORAGE_KEY) === 'lecteur' ? 'lecteur' : 'librairie'
  } catch {
    return 'librairie'
  }
}

export function setStoredWorkspace(profile: WorkspaceProfile): void {
  try {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, profile)
  } catch {
    // Ignore storage errors in restricted contexts.
  }
}

export const NAV_GROUPS: NavGroup[] = [
  {
    id: 'comptoir',
    numeral: 'I.',
    label: 'Comptoir & Rayon',
    sections: [
      { id: 'Comptoir', label: 'Comptoir & Cartons' },
      { id: 'Bibliothèque', label: 'Rayonnage SP' },
    ],
  },
  {
    id: 'atelier',
    numeral: 'II.',
    label: 'Atelier de lecture',
    sections: [
      { id: 'Discussion', label: 'Cahier' },
      { id: 'Fiche éditoriale', label: 'Fiche lecture' },
      { id: 'Graphe', label: 'Planche & Liens' },
      { id: 'Personnages', label: 'Personnages' },
      { id: 'Chapitres', label: 'Feuillets' },
      { id: 'Recherche', label: 'Concordance' },
    ],
  },
  {
    id: 'fonds',
    numeral: 'III.',
    label: 'Catalogue',
    sections: [{ id: 'Explorer', label: 'Fonds classique' }],
  },
  {
    id: 'qualite',
    numeral: 'IV.',
    label: 'Qualité & Équipe',
    secondary: true,
    sections: [
      { id: 'Évaluation', label: 'Épreuves' },
      { id: 'Utilisateurs', label: 'Équipe' },
      { id: 'Aperçu', label: 'Colophon' },
    ],
  },
]

export const READER_NAV_GROUPS: NavGroup[] = [
  {
    id: 'atelier',
    numeral: 'I.',
    label: 'Lecture & Cahier',
    sections: [
      { id: 'Discussion', label: 'Cahier' },
      { id: 'Chapitres', label: 'Feuillets' },
      { id: 'Graphe', label: 'Planche & Liens' },
      { id: 'Personnages', label: 'Personnages' },
      { id: 'Recherche', label: 'Concordance' },
      { id: 'Fiche éditoriale', label: 'Fiche lecture' },
    ],
  },
  {
    id: 'bibliotheque',
    numeral: 'II.',
    label: 'Ma bibliothèque',
    sections: [{ id: 'Bibliothèque', label: 'Mes livres' }],
  },
  {
    id: 'fonds',
    numeral: 'III.',
    label: 'Explorer',
    sections: [{ id: 'Explorer', label: 'Catalogue libre' }],
  },
]

export function visibleNavGroups(
  canManageUsers: boolean,
  profile: WorkspaceProfile = 'librairie',
): NavGroup[] {
  const source = profile === 'lecteur' ? READER_NAV_GROUPS : NAV_GROUPS
  return source
    .map(group => ({
      ...group,
      sections: group.sections.filter(item => item.id !== 'Utilisateurs' || canManageUsers),
    }))
    .filter(group => group.sections.length > 0)
}

export function defaultSectionForProfile(profile: WorkspaceProfile): Section {
  return profile === 'lecteur' ? 'Discussion' : 'Comptoir'
}

export function resolveSectionForProfile(
  current: Section,
  previousProfile: WorkspaceProfile,
  nextProfile: WorkspaceProfile,
  canManageUsers: boolean,
): Section {
  const nextDefault = defaultSectionForProfile(nextProfile)
  if (current === defaultSectionForProfile(previousProfile)) {
    return nextDefault
  }
  const nextGroups = visibleNavGroups(canManageUsers, nextProfile)
  const stillVisible = nextGroups.some(group => group.sections.some(item => item.id === current))
  return stillVisible ? current : nextDefault
}

export function groupForSection(groups: NavGroup[], section: Section): NavGroup {
  return groups.find(group => group.sections.some(item => item.id === section)) ?? groups[0]
}

export function sectionLabel(section: Section, profile: WorkspaceProfile = 'librairie'): string {
  const source = profile === 'lecteur' ? READER_NAV_GROUPS : NAV_GROUPS
  for (const group of source) {
    const found = group.sections.find(item => item.id === section)
    if (found) return found.label
  }
  return section
}
