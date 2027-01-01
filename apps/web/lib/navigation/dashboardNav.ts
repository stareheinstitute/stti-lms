/**
 * The one description of the dashboard's navigation: its destinations, how
 * they group, each section's pages, the "Create" actions, and who sees what.
 * The sidebar, the phone menu and the section tab bars all read it, so a page
 * added here appears everywhere and nowhere else needs editing.
 *
 * Pure: callers pass the facts about the viewer and the organization.
 */
import {
  BookOpen,
  Buildings,
  Chalkboard,
  Circuitry,
  ClipboardText,
  Code,
  Files,
  FlowArrow,
  FolderSimple,
  Garage,
  Globe,
  GraduationCap,
  Headphones,
  House,
  Key,
  Lifebuoy,
  List,
  MagnifyingGlass,
  Palette,
  Plug,
  Pulse,
  Shield,
  ShieldCheck,
  SlidersHorizontal,
  SquaresFour,
  TextAlignLeft,
  UserPlus,
  Users,
  UsersThree,
  Warning,
  Wrench,
} from '@/lib/icons'
import type { ComponentType } from 'react'

export type NavIcon = ComponentType<any>

export interface NavPage {
  id: string
  href: string
  labelKey: string
  fallback?: string
  Icon: NavIcon
}

export interface NavDestination extends NavPage {
  /** Path prefix that marks this destination (and its pages) as current. */
  match: string
  /** Other path prefixes that belong to this destination. */
  aliases?: string[]
  /** Pages listed under the destination; also its tab bar. */
  pages?: NavPage[]
}

export interface NavSection {
  id: 'start' | 'teach' | 'manage'
  /** No heading for the first group. */
  labelKey?: string
  items: NavDestination[]
}

export interface DashboardViewer {
  /** Admins and maintainers: website, organization settings, developers. */
  isOrgStaff: boolean
  canSeeUsers: boolean
  /** The organization's `config.resolved_features`. */
  features: Record<string, { enabled?: boolean } | undefined> | undefined
  /** Whether this deployment ships a feature at all (SSO, LTI, ...). */
  isAvailable: (_feature: string) => boolean
}

const TABS = 'dashboard.organization.settings.tabs'
const USER_TABS = 'dashboard.users.settings.tabs'

const ALL_USERS_PAGES: NavPage[] = [
  { id: 'users', href: '/dash/users/settings/users', labelKey: `${USER_TABS}.users`, Icon: Users },
  { id: 'requests', href: '/dash/users/requests', labelKey: 'classes_area.requests.title', Icon: UserPlus },
  { id: 'usergroups', href: '/dash/users/settings/usergroups', labelKey: `${USER_TABS}.usergroups`, Icon: UsersThree },
  { id: 'roles', href: '/dash/users/settings/roles', labelKey: `${USER_TABS}.roles`, Icon: Shield },
  { id: 'signups', href: '/dash/users/settings/signups', labelKey: `${USER_TABS}.signups_invite`, Icon: UserPlus },
  { id: 'sign-in', href: '/dash/users/settings/sign-in', labelKey: `${USER_TABS}.sign_in`, fallback: 'Sign-in', Icon: Key },
  { id: 'two-factor', href: '/dash/users/settings/two-factor', labelKey: `${USER_TABS}.two_factor`, fallback: 'Two-factor', Icon: ShieldCheck },
  { id: 'audit-logs', href: '/dash/users/settings/audit-logs', labelKey: `${USER_TABS}.audit_logs`, Icon: ClipboardText },
]

/** People pages this deployment ships. */
export function usersPages(isAvailable: DashboardViewer['isAvailable']): NavPage[] {
  return ALL_USERS_PAGES.filter((page) => page.id !== 'audit-logs' || isAvailable('audit_logs'))
}

export const ORGANIZATION_PAGES: NavPage[] = [
  { id: 'overview', href: '/dash/org/settings/overview', labelKey: `${TABS}.overview`, Icon: SquaresFour },
  { id: 'general', href: '/dash/org/settings/general', labelKey: `${TABS}.general`, Icon: TextAlignLeft },
  { id: 'branding', href: '/dash/org/settings/branding', labelKey: `${TABS}.branding`, Icon: Palette },
  { id: 'menu', href: '/dash/org/settings/menu', labelKey: `${TABS}.menu`, fallback: 'Menu', Icon: List },
  // The AI tab draws the AI mark; callers swap it in for this placeholder icon.
  { id: 'categories', href: '/dash/org/categories', labelKey: 'classes_area.categories.title', Icon: SquaresFour },
  { id: 'ai', href: '/dash/org/settings/ai', labelKey: `${TABS}.ai`, fallback: 'AI', Icon: SlidersHorizontal },
  { id: 'other', href: '/dash/org/settings/other', labelKey: `${TABS}.other`, Icon: Wrench },
  { id: 'audit', href: '/dash/org/audit', labelKey: 'insight.audit.title', fallback: 'Audit log', Icon: ClipboardText },
  { id: 'danger', href: '/dash/org/settings/danger', labelKey: `${TABS}.danger`, fallback: 'Danger Zone', Icon: Warning },
]

/** Settings → General, at the switches that turn optional features on and off. */
export const FEATURES_PAGE: NavPage = {
  id: 'features',
  href: '/dash/org/settings/general#features',
  labelKey: 'dashboard.nav.add_features',
  Icon: SlidersHorizontal,
}

const DEVELOPER_PAGES: NavPage[] = [
  { id: 'overview', href: '/dash/developers', labelKey: 'dashboard.developers.tabs.overview', Icon: House },
  { id: 'api', href: '/dash/developers/api', labelKey: `${TABS}.api`, fallback: 'API Access', Icon: Key },
  { id: 'mcp', href: '/dash/developers/mcp', labelKey: `${TABS}.mcp`, Icon: Plug },
  { id: 'automations', href: '/dash/developers/automations', labelKey: `${TABS}.automations`, fallback: 'Automations', Icon: FlowArrow },
  { id: 'seo', href: '/dash/developers/seo', labelKey: `${TABS}.seo`, Icon: MagnifyingGlass },
  { id: 'sso', href: '/dash/developers/sso', labelKey: `${TABS}.sso`, fallback: 'SSO', Icon: ShieldCheck },
  { id: 'lti', href: '/dash/developers/lti', labelKey: 'lti.admin.tab', Icon: GraduationCap },
  { id: 'xapi', href: '/dash/developers/xapi', labelKey: 'xapi.admin.tab', Icon: Pulse },
]

/** Developer pages this deployment ships; the overview always exists. */
export function developerPages(isAvailable: DashboardViewer['isAvailable']): NavPage[] {
  return DEVELOPER_PAGES.filter((page) => page.id === 'overview' || isAvailable(page.id))
}

export function buildDashboardNav(viewer: DashboardViewer): NavSection[] {
  const on = (feature: string) => viewer.features?.[feature]?.enabled === true
  const when = (condition: boolean, item: NavDestination) => (condition ? [item] : [])
  const destination = (id: string, href: string, labelKey: string, Icon: NavIcon, extra: Partial<NavDestination> = {}): NavDestination =>
    ({ id, href, match: href, labelKey, Icon, ...extra })

  return [
    { id: 'start', items: [destination('home', '/dash', 'common.home', House)] },
    {
      id: 'teach',
      labelKey: 'dashboard.nav.section_teach',
      items: [
        destination('courses', '/dash/courses', 'courses.courses', BookOpen),
        destination('classes', '/dash/classes', 'classes_area.classes.title', Chalkboard),
        destination('assignments', '/dash/assignments', 'common.assignments', Files),
        destination('grading', '/dash/grading', 'assessment.queue.title', ClipboardText),
        ...when(on('paths'), destination('paths', '/dash/paths', 'paths.title', Circuitry)),
        ...when(on('folders'), destination('library', '/dash/library', 'library.library', FolderSimple)),
        ...when(on('communities'), destination('communities', '/dash/communities', 'communities.title', Garage)),
        ...when(on('podcasts'), destination('podcasts', '/dash/podcasts', 'podcasts.podcasts', Headphones)),
      ],
    },
    {
      id: 'manage',
      labelKey: 'dashboard.nav.section_manage',
      items: [
        ...when(viewer.canSeeUsers, destination('users', '/dash/users/settings/users', 'common.users', Users, { match: '/dash/users', pages: usersPages(viewer.isAvailable) })),
        ...when(viewer.isOrgStaff, destination('support', '/dash/support', 'support.queue.title', Lifebuoy)),
        ...when(viewer.isOrgStaff, destination('website', '/dash/website', 'website.title', Globe, { aliases: ['/dash/org/landing-builder'] })),
        ...when(viewer.isOrgStaff, destination('organization', '/dash/org/settings/overview', 'common.organization', Buildings, {
          match: '/dash/org',
          pages: [...ORGANIZATION_PAGES, FEATURES_PAGE],
        })),
        ...when(viewer.isOrgStaff, destination('developers', '/dash/developers', 'dashboard.developers.breadcrumb', Code, {
          pages: developerPages(viewer.isAvailable),
        })),
      ],
    },
  ]
}

/** Whether `pathname` is inside the area that starts at `match`. */
export function isCurrentPath(pathname: string, match: string): boolean {
  const path = pathname.replace(/^\/orgs\/[^/]+/, '').replace(/\/+$/, '') || '/'
  // Home would otherwise be a prefix of every dashboard page.
  if (match === '/dash') return path === '/dash'
  return path === match || path.startsWith(match + '/')
}

/** The destination `pathname` belongs to; the longest matching prefix wins. */
export function currentDestinationId(pathname: string, sections: NavSection[]): string | undefined {
  return sections
    .flatMap((section) => section.items)
    .flatMap((item) => [item.match, ...(item.aliases ?? [])].map((match) => ({ id: item.id, match })))
    .filter(({ match }) => isCurrentPath(pathname, match))
    .sort((a, b) => b.match.length - a.match.length)[0]?.id
}

/** The page of a section that `pathname` is on; the longest match wins. */
export function currentPageId(pathname: string, pages: NavPage[]): string | undefined {
  return pages
    .filter((page) => !page.href.includes('#'))
    .filter((page) => (page.href === '/dash/developers' ? isCurrentPath(pathname, page.href) && /\/developers\/?$/.test(pathname) : isCurrentPath(pathname, page.href)))
    .sort((a, b) => b.href.length - a.href.length)[0]?.id
}

export interface CreateAction {
  id: 'course' | 'invite'
  href: string
  labelKey: string
  Icon: NavIcon
}

export interface CreateRights {
  canCreateCourse: boolean
  canSeeUsers: boolean
}

/** What the sidebar's Create button offers this viewer. */
export function createActions({ canCreateCourse, canSeeUsers }: CreateRights): CreateAction[] {
  const actions: CreateAction[] = []
  if (canCreateCourse) actions.push({ id: 'course', href: '/dash/courses?new=true', labelKey: 'dashboard.nav.create_course', Icon: BookOpen })
  if (canSeeUsers) actions.push({ id: 'invite', href: '/dash/users/settings/signups', labelKey: 'dashboard.nav.invite_people', Icon: UserPlus })
  return actions
}
