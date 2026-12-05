import { describe, expect, test } from 'bun:test'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

// The dashboard home leads with the work that is waiting. It carries no plan,
// usage or feature cards, and its strings exist in every language.
const root = join(import.meta.dir, '..')
const read = (p) => readFileSync(join(root, p), 'utf8')

describe('dashboard home', () => {
  test('shows the counts, the waiting list, recent courses and the website', () => {
    const home = read('components/Dashboard/Home/DashboardHome.tsx')
    for (const block of ['<ContentOverview />', '<WaitingPanel />', '<RecentCourses />', '<WebsiteCard />']) expect(home).toContain(block)
    for (const gone of ['PlanChip', 'usePlan', 'UsageOverview', 'FeaturesCard', 'RecentMembers', 'AICredits']) expect(home).not.toContain(gone)
  })

  test('the waiting list reads unread staff notifications and can mark them done', () => {
    const panel = read('components/Dashboard/Home/WaitingPanel.tsx')
    expect(panel).toContain("useNotificationFeed({ audience: 'admin', unreadOnly: true")
    expect(panel).toContain("feed.act('read', [uuid])")
    // A member waiting to be verified opens on the tab that verifies them.
    expect(panel).toContain('?user=${user.id}&utab=security')
  })

  test('every language has the waiting list strings with its own plural forms', () => {
    const files = readdirSync(join(root, 'locales')).filter((f) => f.endsWith('.json'))
    const load = (f) => JSON.parse(read(`locales/${f}`))
    const english = load('en.json').dashboard.home.waiting
    const plain = Object.keys(english).filter((k) => !k.startsWith('more_members_'))
    expect(files.length).toBe(22)
    for (const file of files) {
      const waiting = load(file).dashboard.home.waiting
      for (const key of plain) expect(`${file} ${key} ${Boolean(waiting[key])}`).toBe(`${file} ${key} true`)
      expect(waiting.show_all).toContain('{{total}}')
      const forms = new Intl.PluralRules(file.replace('.json', '')).resolvedOptions().pluralCategories
      for (const form of forms) {
        // "many" in es, fr, it and pt covers only millions; "other" stands in.
        if (form === 'many' && ['es.json', 'fr.json', 'it.json', 'pt.json'].includes(file)) continue
        expect(`${file} ${form} ${Boolean(waiting[`more_members_${form}`])}`).toBe(`${file} ${form} true`)
      }
    }
  })
})
