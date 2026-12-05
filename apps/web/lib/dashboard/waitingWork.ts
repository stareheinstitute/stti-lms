/**
 * What is waiting for a staff member on the dashboard home. Notifications say
 * what happened; the rest is read from the current state of members, the
 * website and courses, so a row disappears when the work is actually done.
 */

export type WaitingSources = {
  /** Unread staff notifications, newest first. */
  notifications: { notification_uuid: string; category: string; read: boolean; important: boolean }[]
  /** Members who have not verified their email: a first page, with the full count. */
  unverified: { items: any[]; total: number }
  /** The website's home page, when the org has a website. */
  homePage: { published: boolean; has_unpublished_changes: boolean } | null
  courses: { course_uuid: string; name: string; published: boolean; update_date?: string }[]
}

export type WaitingRow =
  | { kind: 'notification'; key: string; item: WaitingSources['notifications'][number] }
  | { kind: 'member'; key: string; member: any }
  | { kind: 'website'; key: string; published: boolean }
  | { kind: 'draft'; key: string; course: WaitingSources['courses'][number] }

/** The app carries no plan screens, so plan notices are not work. */
const IGNORED_CATEGORIES = new Set(['plan'])

/** How many rows of one kind show before "Show all". */
export const ROWS_PER_KIND = { notification: 6, member: 3, website: 1, draft: 3 } as const

const edited = (course: { update_date?: string }) => new Date(course.update_date || 0).getTime() || 0

/**
 * `rows` in the order they should be handled: what people sent (important
 * first), then people waiting to get in, then the website, then drafts.
 * `total` counts all waiting work, including members beyond the first page.
 */
export function waitingWork({ notifications, unverified, homePage, courses }: WaitingSources) {
  const notices: WaitingRow[] = notifications
    .filter((n) => !n.read && !IGNORED_CATEGORIES.has(n.category))
    .sort((a, b) => Number(b.important) - Number(a.important))
    .map((item) => ({ kind: 'notification', key: item.notification_uuid, item }))
  const members: WaitingRow[] = unverified.items.map((member) => ({ kind: 'member', key: `member-${member.user.id}`, member }))
  const website: WaitingRow[] =
    homePage && (!homePage.published || homePage.has_unpublished_changes)
      ? [{ kind: 'website', key: 'website', published: homePage.published }]
      : []
  const drafts: WaitingRow[] = courses
    .filter((c) => !c.published)
    .sort((a, b) => edited(b) - edited(a))
    .map((course) => ({ kind: 'draft', key: course.course_uuid, course }))

  const rows = [...notices, ...members, ...website, ...drafts]
  const unlisted = Math.max(unverified.total - unverified.items.length, 0)
  return { rows, total: rows.length + unlisted, unlistedMembers: unlisted }
}

/** The short list: the first few rows of each kind. */
export function firstOfEachKind(rows: WaitingRow[]): WaitingRow[] {
  const seen: Record<string, number> = {}
  return rows.filter((row) => (seen[row.kind] = (seen[row.kind] || 0) + 1) <= ROWS_PER_KIND[row.kind])
}
