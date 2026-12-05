import { describe, expect, test } from 'bun:test'
import { firstOfEachKind, waitingWork } from '../lib/dashboard/waitingWork'

const nothing = { notifications: [], unverified: { items: [], total: 0 }, homePage: null, courses: [] }

describe('what is waiting on the dashboard', () => {
  test('nothing waiting gives an empty list', () => {
    const work = waitingWork({ ...nothing, homePage: { published: true, has_unpublished_changes: false }, courses: [{ course_uuid: 'c1', name: 'Done', published: true }] })
    expect(work).toEqual({ rows: [], total: 0, unlistedMembers: 0 })
  })

  test('orders notifications (important first), members, website, then newest drafts', () => {
    const work = waitingWork({
      notifications: [
        { notification_uuid: 'n-old', category: 'teaching', read: false, important: false },
        { notification_uuid: 'n-urgent', category: 'people', read: false, important: true },
      ],
      unverified: { items: [{ user: { id: 7 } }], total: 1 },
      homePage: { published: true, has_unpublished_changes: true },
      courses: [
        { course_uuid: 'older', name: 'Older', published: false, update_date: '2026-01-01' },
        { course_uuid: 'live', name: 'Live', published: true },
        { course_uuid: 'newer', name: 'Newer', published: false, update_date: '2026-03-01' },
      ],
    })
    expect(work.rows.map((r) => r.key)).toEqual(['n-urgent', 'n-old', 'member-7', 'website', 'newer', 'older'])
    expect(work.total).toBe(6)
  })

  test('read notifications and plan notices are not work', () => {
    const work = waitingWork({
      ...nothing,
      notifications: [
        { notification_uuid: 'seen', category: 'teaching', read: true, important: false },
        { notification_uuid: 'plan', category: 'plan', read: false, important: true },
      ],
    })
    expect(work.rows).toEqual([])
  })

  test('an unpublished home page is waiting', () => {
    const work = waitingWork({ ...nothing, homePage: { published: false, has_unpublished_changes: false } })
    expect(work.rows).toEqual([{ kind: 'website', key: 'website', published: false }])
  })

  test('counts unverified members beyond the first page', () => {
    const work = waitingWork({ ...nothing, unverified: { items: [{ user: { id: 1 } }, { user: { id: 2 } }], total: 40 } })
    expect(work.total).toBe(40)
    expect(work.unlistedMembers).toBe(38)
  })

  test('the short list keeps a few of each kind', () => {
    const courses = Array.from({ length: 5 }, (_, i) => ({ course_uuid: `d${i}`, name: `Draft ${i}`, published: false }))
    const { rows } = waitingWork({ ...nothing, courses, unverified: { items: [{ user: { id: 1 } }], total: 1 } })
    expect(firstOfEachKind(rows).map((r) => r.kind)).toEqual(['member', 'draft', 'draft', 'draft'])
  })
})
